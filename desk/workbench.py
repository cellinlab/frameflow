"""Append-only review workspaces over referenced, locally verified media."""

import os
import re
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path
from urllib.parse import quote

from .review_clock import anchors, bind, locate
from .review_io import (
    digest,
    fingerprint,
    local,
    new_folder,
    number,
    protected,
    read,
    require,
    write,
)

FIELDS = ("media", "source", "srt", "timeline", "insert")
KINDS = {"keep", "pace", "comment", "sound", "cut", "caption", "layout"}


def input_files(root, spec):
    return {key: local(root / spec[key]) for key in FIELDS if key in spec}


def versions(root):
    return sorted(
        p for p in root.iterdir() if re.fullmatch(r"v\d{6}-[a-f0-9]{12}", p.name)
    )


def load(folder, check_files=True):
    require(not folder.is_symlink(), "禁止版本链接")
    doc = read(folder / "review.json")
    require(folder.name == doc["version"] and key(doc) == folder.name, "版本指纹不符")
    if check_files:
        for name, path in input_files(folder.parent, doc["plan"]).items():
            require(
                digest(path) == doc["stamps"][name],
                f"素材已变，请改用新文件并重新核对 {name}",
            )
    return doc


def key(doc):
    return (
        f"v{doc['number']:06d}-"
        + fingerprint({k: v for k, v in doc.items() if k != "version"})[:12]
    )


def imported(batch, doc, parent):
    require(
        batch["format"] == "frameflow.notes/v1"
        and batch["version"] in (None, parent)
        and isinstance(batch["rows"], list)
        and 0 < len(batch["rows"]) <= 500,
        "批注版本已过期或清单无效",
    )
    rows = []
    for row in batch["rows"]:
        if row["sha"] != doc["stamps"]["media"]:
            require(batch["version"] is None, "批注媒体已变")
            continue  # Native multi-player sheets are partitioned by exact file digest.
        at, end, box = row["at"], row["end"], row["box"]
        require(
            row["kind"] in KINDS
            and isinstance(row["text"], str)
            and 0 < len(row["text"].strip()) <= 1200
            and number(at)
            and 0 <= at < doc["clock"]["seconds"]
            and (
                end is None
                and row["kind"] not in ("keep", "pace")
                or number(end)
                and end > at
            ),
            "批注文字、类型或范围无效",
        )
        if box is not None:
            require(
                doc["clock"]["video"]
                and len(box) == 4
                and all(number(n) and n >= 0 for n in box)
                and min(box[2:]) > 0
                and max(box[0] + box[2], box[1] + box[3]) <= 1.000001,
                "框选越界",
            )
        note = dict(
            at=at,
            end=end,
            box=box,
            text=row["text"].strip(),
            kind=row["kind"],
            origin=parent or "导入",
            sha=row["sha"],
            **anchors(doc["clock"], at, end),
        )
        note["id"] = fingerprint(note)[:16]
        rows.append(note)
    require(rows, "没有匹配本片的批注，请核对版本与文件")
    if len(rows) != len(batch["rows"]):
        print(
            "另有",
            len(batch["rows"]) - len(rows),
            "条其他媒体批注，请分别导入，不要丢弃修改单",
        )
    return rows


def proof(root, target, doc, rows):
    """Capture immutable clean evidence, even when file:// canvas readback is blocked."""
    if not rows or not doc["clock"]["video"]:
        return
    from PIL import Image, ImageDraw

    from .shot_render import proof_frame

    for n in rows:
        if not doc["clock"]["video"]:
            continue
        path = target / (n["id"] + ".jpg")
        t = min(
            n["at"], max(0, doc["clock"]["seconds"] - 1 / (doc["clock"]["fps"] or 25))
        )
        if n["origin"] != "导入" and (
            doc["actions"]
            or doc["layout"]["subtitle"]
            or doc["layout"]["fit"] == "cover"
            or "size" in doc["plan"]
        ):
            proof_frame(doc, input_files(root, doc["plan"]), t, path)
        else:
            subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-xerror",
                    "-protocol_whitelist",
                    "file",
                    "-ss",
                    str(t),
                    "-i",
                    root / doc["plan"]["media"],
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=960:960:force_original_aspect_ratio=decrease",
                    "-q:v",
                    "2",
                    "-n",
                    path,
                ],
                check=True,
            )
        require(path.is_file(), "截帧失败，请复核源视频")
        if n["box"]:
            x, y, w, h = n["box"]
            with Image.open(path) as im:
                W, H = im.size
                ImageDraw.Draw(im).rectangle(
                    (x * W, y * H, (x + w) * W, (y + h) * H), outline="#ffc05a", width=4
                )
                im.save(path.with_suffix(".marked.jpg"), quality=92)


def apply_locks(plan, locks):
    actions = {obj["id"]: obj for obj in plan.get("actions", [])}
    require(len(actions) == len(plan.get("actions", [])), "动作 ID 重复")
    for name, values in locks.items():
        if name == "captions":
            continue
        if name == "layout":
            require(
                set(values)
                <= {"focus", "size", "fit", "pip", "cover", "caption_pos", "subtitle"},
                "未知构图调整",
            )
            plan.update(values)
        else:
            require(
                name in actions
                and set(values)
                <= {
                    "target",
                    "bend",
                    "zoom",
                    "sound",
                    "start",
                    "end",
                    "hit",
                    "label",
                    "origin",
                },
                "手调动作丢失或字段错误，请保留原 ID",
            )
            actions[name].update(values)
    return plan


def page(root, doc, history):
    from .review_notes import ASSETS, annotate, inline

    def entry(d):
        clock = d["clock"]
        return dict(
            version=d["version"],
            message=d["message"],
            spans=clock["spans"],
            url=quote(d["plan"]["media"]),
            video=clock["video"],
            seconds=clock["seconds"],
            sha=d["stamps"]["media"],
            cues=clock["cues"] if d is doc or d["layout"]["subtitle"] else [],
            actions=d.get("actions", []),
            layout=d["layout"],
            insert=quote(d["plan"].get("insert", "")),
        )

    movie = entry(doc)
    data = dict(
        movie=movie,
        previous=[entry(d) for d in history],
        notes=doc["notes"],
        locks=doc["locks"],
        title=doc["plan"]["title"],
        project=doc["project"],
    )
    html = (ASSETS / "workbench.html").read_text(encoding="utf8")
    html = html.replace(
        "/*PLAYER*/", (ASSETS / "workbench.js").read_text(encoding="utf8")
    )
    html = html.replace("/*REVIEW_DATA*/", inline(data))
    return annotate(html, version=doc["version"], timeline={"cues": movie["cues"]})


def construct(args, root, previous):
    old = previous[-1] if previous else None
    parent = old["version"] if old else None
    require(parent == args.base, "请以当前版本的完整编号继续，旧版不可覆盖")
    source = old
    if args.restore:
        require(
            not any([args.plan, args.notes, args.manual, args.unlock, args.release]),
            "恢复只生成新版本",
        )
        source = next((v for v in previous if v["version"] == args.restore), None)
        require(source, "没有这个历史版本")
        load(root / args.restore)
    if args.plan:
        if args.plan.suffix.lower() == ".json":
            draft = read(args.plan)
        else:
            movie = local(args.plan)
            draft = dict(project=movie.stem, title=movie.stem, media=str(movie))
        require(
            {"project", "title", "media"} <= draft.keys(),
            "请提供包含 project、title、media 的完整计划，手调差异使用 --manual",
        )
        require("playback" not in draft, "使用 FrameFlow 的 timeline.json 或显式 map")
        for k, p in input_files(args.plan.resolve().parent, draft).items():
            draft[k] = os.path.relpath(p, root)
    else:
        require(source, "首次审片需要计划")
        draft = deepcopy(source["proposal"])
    require(
        isinstance(draft.get("title"), str) and draft["title"].strip(), "需要视频名称"
    )
    locks = deepcopy(source["locks"]) if source else {}
    for name in args.unlock:
        require(name in locks, "没有这项人工调整")
        del locks[name]
    if args.manual:
        patch = read(args.manual)
        require(old and patch["base"] == parent, "请按当前版提交人工修改")
        require(patch["locks"] and isinstance(patch["locks"], dict), "手调内容为空")
        for name, values in patch["locks"].items():
            require(isinstance(values, dict) and values, "手调必须按字段提供")
            locks.setdefault(name, {}).update(values)
    plan = apply_locks(deepcopy(draft), locks)
    files = input_files(root, plan)
    stamps = {k: digest(v) for k, v in files.items()}
    clock = bind(plan, files, stamps)
    for word, replacement in locks.get("captions", {}).items():
        matches = [
            c
            for c in clock["cues"]
            if ",".join(str(i) for i in c.get("ids", [])) == word
        ]
        require(
            word
            and len(matches) == 1
            and isinstance(replacement, str)
            and replacement.strip(),
            "手调字幕对应的原词组丢失、切分变化或为空",
        )
        matches[0]["zh"] = replacement
    require(
        not old
        or old["project"] == plan["project"]
        and old["clock"]["source"] == clock["source"],
        "不同项目或原片，不能跨片续改",
    )
    require(
        isinstance(plan["project"], str) and plan["project"].strip(), "缺少项目标识"
    )
    doc = dict(
        number=len(previous) + 1,
        project=plan["project"],
        parent=parent,
        proposal=draft,
        plan=plan,
        stamps=stamps,
        locks=locks,
        clock=clock,
        message=args.message or ("恢复 " + args.restore if args.restore else "审片"),
        restored=args.restore,
    )
    from .shot_motion import compile_shots

    doc.update(compile_shots(plan, clock, files))
    notes = {n["id"]: n for n in old["notes"]} if old else {}
    for identity in args.release:
        require(
            identity in notes
            and notes[identity]["kind"] in ("keep", "pace")
            and args.message,
            "解除保护需要指定批注 ID 和原因",
        )
        notes[identity] = dict(notes[identity], kind="comment", released=args.message)
    incoming = imported(read(args.notes), old or doc, parent) if args.notes else []
    fresh = []
    for n in incoming:
        if n["id"] not in notes:
            n["image"] = f"{n['id']}.jpg" if clock["video"] else None
            n["edition"] = doc["number"]
            notes[n["id"]] = n
            fresh.append(n)
    doc["notes"] = [locate(n, clock) for n in notes.values()]
    if (
        old
        and not args.restore
        and all(
            old[k] == doc[k]
            for k in [
                "proposal",
                "plan",
                "locks",
                "stamps",
                "notes",
                "actions",
                "layout",
            ]
        )
    ):
        return old, []
    doc["version"] = key(doc)
    return doc, fresh


def bench(parser, argv):
    parser.add_argument(
        "plan", nargs="?", type=Path, help="本机视频、音轨或完整 plan.json"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base")
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--manual", type=Path)
    parser.add_argument("--restore")
    parser.add_argument("--message")
    parser.add_argument("--unlock", action="append", default=[])
    parser.add_argument("--release", action="append", default=[])
    args = parser.parse_args(argv)
    root = protected(args.out) if args.out.exists() else new_folder(args.out)
    require(
        not (root / ".bench.lock").is_symlink()
        and (not any(root.iterdir()) or (root / ".bench.lock").is_file()),
        "目标非空，请使用本工具新建的工作台目录",
    )
    with (root / ".bench.lock").open("a") as guard:
        if os.name == "nt":
            import msvcrt

            guard.seek(0)
            msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(guard, fcntl.LOCK_EX)
        folders = versions(root)
        require(
            not any(
                p.name not in {".bench.lock", "index.html"} and p not in folders
                for p in root.iterdir()
            )
            and (folders or not (root / "index.html").exists()),
            "请使用独立工作台目录",
        )
        history = [load(d, False) for d in folders]
        for n, doc in enumerate(history):
            require(
                doc["number"] == n + 1
                and doc["parent"] == (history[n - 1]["version"] if n else None),
                "历史版本不完整",
            )
        if folders:
            load(folders[-1])
        doc, fresh = construct(args, root, history)
        dest = root / doc["version"]
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                temp = Path(tmp)
                proof(root, temp, history[-1] if history else doc, fresh)
                write(temp / "review.json", doc)
                html = page(root, doc, list(reversed(history)))
                (temp / "index.html").write_text(
                    html.replace(
                        "<head>",
                        '<head><base href="../"><meta name="frameflow-snapshot">',
                        1,
                    ),
                    encoding="utf8",
                )
                temp.rename(dest)
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as f:
            f.write(
                (dest / "index.html")
                .read_bytes()
                .replace(b'<base href="../"><meta name="frameflow-snapshot">', b"", 1)
            )
        os.replace(f.name, root / "index.html")
        print(doc["version"], root / "index.html")
