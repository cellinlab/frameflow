"""FrameFlow: a local, explicit edit plan. Python 3.10+."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / "context/platforms.json"
for folder in ["/opt/homebrew/opt/ffmpeg-full/bin", "/usr/local/opt/ffmpeg-full/bin"]:
    if Path(folder, "ffmpeg").is_file():
        os.environ["PATH"] = folder + os.pathsep + os.environ["PATH"]
        break


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write(path, value):
    with open(path, "x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)


def run(*args):
    return subprocess.check_output(args).decode()


def ff(*args):
    run("ffmpeg", "-nostdin", "-v", "error", "-n", *map(str, args))


def doctor():
    if not all(shutil.which(x) for x in ("ffmpeg", "ffprobe")):
        raise ValueError("Install FFmpeg and FFprobe")
    if " ass " not in run("ffmpeg", "-hide_banner", "-filters"):
        raise ValueError("Use FFmpeg with libass")
    if "libx264 " not in run("ffmpeg", "-hide_banner", "-encoders"):
        raise ValueError("Use FFmpeg with libx264")
    print("Ready:", run("ffmpeg", "-version").splitlines()[0])


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def probe(src):
    data = json.loads(
        run(
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(src),
        )
    )
    if not {"video", "audio"} <= {x["codec_type"] for x in data["streams"]}:
        raise ValueError("Need video and audio")
    return float(data["format"]["duration"])


def words(raw):
    # Normalized seconds, Whisper JSON seconds, or Doubao utterances in ms.
    if isinstance(raw, list):
        return raw
    if "segments" in raw:
        return [
            [w["word"], w["start"], w["end"]]
            for s in raw["segments"]
            for w in s["words"]
        ]
    result = raw.get("result", raw)
    return [
        [w["text"], w["start_time"] / 1000, w["end_time"] / 1000]
        for u in result["utterances"]
        for w in u["words"]
    ]


def validate_words(ws, duration):
    if not ws:
        raise ValueError("Need word timestamps")
    last = 0
    for i, (text, start, end) in enumerate(ws):
        if (
            type(start) not in (float, int)
            or type(end) not in (float, int)
            or not isinstance(text, str)
            or not text.strip()
            or not last <= start < end <= duration + 0.001
        ):
            raise ValueError(
                f"Check word {i}: expected non-overlapping seconds inside source"
            )
        last = end


def init(src, raw, path):
    ws = words(read(raw))
    validate_words(ws, probe(src))
    write(
        path,
        dict(
            source_sha256=digest(src),
            anchor=0.5,
            words=ws,
            keep=[[0, len(ws) - 1]],
            captions=[],
            posts={k: ["", ""] for k in read(DEFAULT)},
        ),
    )


def compile_plan(plan, duration, platforms):
    ws = plan["words"]
    validate_words(ws, duration)
    if (
        type(plan["anchor"]) not in (float, int)
        or not 0 <= plan["anchor"] <= 1
        or platforms.keys() != read(DEFAULT).keys()
    ):
        raise ValueError("Check anchor and platform keys")
    needs_en = False
    for key, (name, layout, lang) in platforms.items():
        if layout not in ["portrait", "landscape"] or lang not in ["zh", "zh+en"]:
            raise ValueError("Unknown layout/language")
        needs_en |= lang == "zh+en"
        title, copy = plan["posts"][key]
        if not all(isinstance(x, str) and x.strip() for x in [title, copy, name]):
            raise ValueError(f"Fill title and copy for {key}")
    spans = []
    times = {}
    previous = -1
    cursor = 0
    for a, b in plan["keep"]:
        if type(a) != int or type(b) != int or not previous < a <= b < len(ws):
            raise ValueError("Keep ranges must increase without overlap")
        start, end = ws[a][1], ws[b][2]
        spans.append([start, end, cursor])
        for i in range(a, b + 1):
            times[i] = (cursor + ws[i][1] - start, cursor + ws[i][2] - start)
        previous = b
        cursor += end - start
    captions = []
    covered = []
    for a, b, zh, en in plan["captions"]:
        if (
            type(a) != int
            or type(b) != int
            or not 0 <= a <= b < len(ws)
            or not zh.strip()
            or (needs_en and not en.strip())
        ):
            raise ValueError("Check caption indices and translations")
        if a not in times or b not in times:
            raise ValueError("Caption references deleted words")
        covered.extend(range(a, b + 1))
        captions.append([times[a][0], times[b][1], zh, en])
    if not spans or list(times) != covered:
        raise ValueError("Caption every kept word exactly once in order")
    for key, time in plan.get("cover_times", {}).items():
        if (
            key not in platforms
            or type(time) not in (float, int)
            or not 0 <= time < cursor
        ):
            raise ValueError("Invalid poster platform or time")
    return spans, captions, cursor


def cut(src, spans):
    filters = []
    for i, (a, b, _) in enumerate(spans):
        filters.extend(
            [
                f"[0:v:0]trim=start={a}:end={b},setpts=PTS-STARTPTS[v{i}]",
                f"[0:a:0]atrim=start={a}:end={b},asetpts=PTS-STARTPTS[a{i}]",
            ]
        )
    filters.append(
        "".join(f"[v{i}][a{i}]" for i in range(len(spans)))
        + f"concat=n={len(spans)}:v=1:a=1[v][a]"
    )
    ff(
        "-i",
        src,
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-map_metadata",
        "-1",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "15",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "master.mp4",
    )


def stamp(t):
    m, cs = divmod(round(t * 100), 6000)
    return f"{m // 60}:{m % 60:02}:{cs // 100:02}.{cs % 100:02}"


def clean(s):
    return " ".join(s.split()).translate(
        str.maketrans({"{": "｛", "}": "｝", chr(92): "／"})
    )


def subtitle(path, w, h, rows, bilingual, cover=False):
    size = round(min(w, h) * (0.088 if cover else 0.055))
    font = os.environ.get(
        "FRAMEFLOW_FONT",
        "PingFang SC" if sys.platform == "darwin" else "Noto Sans CJK SC",
    )
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Base,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00141010,&H60000000,-1,0,0,0,100,100,0,0,1,{max(1, size // 14)},1,2,{w // 12},{w // 12},{round(h * 0.18)},1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    for a, b, zh, en in rows:
        line = clean(zh)
        if bilingual:
            line += r"\N{\fs" + str(round(size * 0.74)) + "}" + clean(en)
        head += f"Dialogue: 0,{stamp(a)},{stamp(b)},Base,,0,0,0,,{line}\n"
    Path(path).write_text(head, encoding="utf-8")


def render(src, plan, out, platforms, short, x_cover=None):
    if x_cover is not None:
        x_cover = x_cover.resolve(strict=True)
        if "x" not in platforms or x_cover.suffix.lower() not in (".jpg", ".jpeg"):
            raise ValueError("Expected a JPEG for the X output")
    src = src.resolve(strict=True)
    if digest(src) != plan["source_sha256"]:
        raise ValueError("Source hash differs from timing plan")
    spans, captions, total = compile_plan(plan, probe(src), platforms)
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    old = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            cut(src, spans)
            write(out / "timeline.json", dict(spans=spans, captions=captions))
            items = []
            for k, (name, layout, lang) in platforms.items():
                title, copy = plan["posts"][k]
                wide = round(short * 16 / 9 / 2) * 2
                w, h = (short, wide) if layout == "portrait" else (wide, short)
                vf = (
                    f"scale={w}:{h}:force_original_aspect_ratio=increase,"
                    f"crop={w}:{h}:(iw-ow)*{plan['anchor']}:(ih-oh)/2,setsar=1"
                )
                subtitle(k + ".ass", w, h, captions, lang == "zh+en")
                shutil.copy(k + ".ass", out)
                t = plan.get("cover_times", {}).get(k, min(total * 0.5, 5.1))
                if not 0 <= t < total:
                    raise ValueError("Cover time outside edit")
                subtitle("poster.ass", w, h, [[0, total, title, ""]], False, True)
                poster = out / (k + ".jpg")
                if k == "x" and x_cover is not None:
                    info = json.loads(run("ffprobe", "-v", "error", "-select_streams", "V:0",
                                          "-show_entries", "stream=codec_name,width,height",
                                          "-of", "json", str(x_cover)))["streams"]
                    if not info or (info[0]["codec_name"], info[0]["width"], info[0]["height"]) != ("mjpeg", w, h):
                        raise ValueError(f"Expected a {w}x{h} JPEG for X")
                    shutil.copyfile(x_cover, poster)
                else:
                    ff(
                        "-ss",
                        t,
                        "-i",
                        "master.mp4",
                        "-frames:v",
                        "1",
                        "-vf",
                        vf + ",ass=poster.ass",
                        "-q:v",
                        "2",
                        poster,
                    )
                if not poster.is_file():
                    raise ValueError("Choose an earlier poster time")
                body = vf + ",ass=" + k + ".ass"
                filters = ["-vf", body]
                if k == "x":
                    # Apply after subtitles. Keep the original frame clock and audio.
                    filters = [
                        "-i", poster, "-filter_complex",
                        f"[0:v]{body}[base];[1:v]format=yuva420p[cover];"
                        "[base][cover]overlay=enable='eq(n,0)'[v]",
                        "-map", "[v]", "-map", "0:a:0", "-force_key_frames", "expr:eq(n,1)",
                    ]
                ff(
                    "-i",
                    "master.mp4",
                    *filters,
                    "-map_metadata",
                    "-1",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "18",
                    "-c:a",
                    "copy",
                    "-movflags",
                    "+faststart",
                    out / (k + ".mp4"),
                )
                items.append(
                    dict(
                        id=k,
                        name=name,
                        title=title,
                        copy=copy,
                        layout=layout,
                        lang=lang,
                    )
                )
            write(out / "posts.json", items)
            html = (ROOT / "review.html").read_text(encoding="utf-8")
            (out / "index.html").write_text(
                html.replace("/*ITEMS*/", json.dumps(items).replace("<", r"\u003c")),
                encoding="utf-8",
            )
        finally:
            os.chdir(old)
    print(out / "index.html")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("doctor")
    i = sub.add_parser("init")
    for key in ["source", "words", "plan"]:
        i.add_argument(key, type=Path)
    for action in ["demo", "render", "check"]:
        s = sub.add_parser(action)
        if action != "demo":
            s.add_argument("source", type=Path)
            s.add_argument("plan", type=Path)
        if action != "check":
            s.add_argument("out", type=Path)
            s.add_argument("--x-cover", type=Path, help="Approved JPEG at the exact X output size")
            s.add_argument(
                "--short",
                type=int,
                choices=[360, 720, 1080],
                default=360 if action == "demo" else 1080,
            )
        s.add_argument("--platforms", type=Path, default=DEFAULT)
    a = p.parse_args()
    doctor()
    if a.action == "doctor":
        return
    if a.action == "init":
        return init(a.source, a.words, a.plan)
    platforms = read(a.platforms)
    if a.action == "demo":
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "bars.mp4"
            ff(
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=960x540:rate=30:duration=6",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=330:duration=6",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                src,
            )
            plan = read(ROOT / "examples/demo.json")
            plan["source_sha256"] = digest(src)
            render(src, plan, a.out, platforms, a.short, a.x_cover)
    elif a.action == "check":
        plan = read(a.plan)
        if digest(a.source) != plan["source_sha256"]:
            raise ValueError("Source hash mismatch")
        print("Edited seconds:", compile_plan(plan, probe(a.source), platforms)[2])
    else:
        render(a.source, read(a.plan), a.out, platforms, a.short, a.x_cover)


if __name__ == "__main__":
    try:
        main()
    except (
        AttributeError,
        ValueError,
        KeyError,
        TypeError,
        OSError,
        subprocess.CalledProcessError,
    ) as e:
        sys.exit(f"FrameFlow: {e}")
