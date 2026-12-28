"""Private, immutable review outputs and common local media readers."""

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

from frameflow import digest as digest

ROOT = Path(__file__).resolve().parents[1]


def require(condition, why):
    if not condition:
        raise ValueError(why)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def local(path):
    p = Path(path).resolve(strict=True)
    require(p.is_file(), "需要本地文件")
    return p


def protected(path):
    path = Path(path)
    root = path.resolve(strict=True)
    require(root.is_dir() and not path.is_symlink(), "需要本机目录，不能用链接")
    if root.is_relative_to(ROOT):
        require(
            any(root.is_relative_to(ROOT / d) for d in ("private", "demo", "out")),
            "仓库内的工作台和试片只放在 private/、demo/ 或 out/ 下",
        )
    return root


def new_folder(path):
    path = Path(path)
    require(path.name not in ("", ".", ".."), "请提供新目录")
    out = path.resolve()
    if out.is_relative_to(ROOT):
        require(
            any(out.is_relative_to(ROOT / d) for d in ("private", "demo", "out")),
            "请在 private/、demo/ 或 out/ 中创建新目录",
        )
    out.mkdir(mode=0o700, parents=True)
    return protected(out)


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write("\n")


def stamp(s):
    m = re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})", s)
    require(m, "字幕时间无效")
    h, minute, sec, ms = map(int, m.groups())
    return ((h * 60 + minute) * 60 + sec) * 1000 + ms


def subtitles(path):
    rows = []
    for block in re.split(
        r"\n\s*\n", local(path).read_text(encoding="utf-8-sig").strip()
    ):
        n, span, body = block.split("\n", 2)
        a, b = map(stamp, span.split(" --> "))
        require(
            n.isdigit() and body.strip() and b > a >= (rows[-1][1] if rows else 0),
            "字幕重叠、乱序或内容缺失",
        )
        rows.append((a, b, body.strip()))
    return rows


def probe(path):
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                local(path),
            ]
        )
    )
    require("hls" not in info["format"]["format_name"], "仅接受本地媒体文件")
    return info
