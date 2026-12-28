"""Optional, local review tools. Inputs are never rewritten."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import frameflow as f


def signature(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def read_edit(path):
    return f.read(path / "timeline.json")


def compare_rows(a, b):
    if any(a[k] != b[k] for k in ("source", "words_sha256")):
        raise ValueError("Compare edits from the same source and immutable word list")
    clocks = [dict(t["clock"]) for t in (a, b)]
    markers = []
    for t in (a, b):
        cues = {}
        for (start, end), (at, until, zh, en) in zip(t["ids"], t["captions"], strict=True):
            for i in range(start, end + 1):
                cues[i] = [zh, round(len(en) / (until - at), 2)]
        markers.append(cues)
    # Split at all subtitle boundaries, including deletions and regrouped captions.
    edges = sorted({i for t in (a, b) for x, y in t["ids"] for i in (x, y + 1)})
    rows = []
    for x, y in zip(edges, edges[1:]):
        times = [c.get(x) for c in clocks]
        if times == [None, None]:
            continue
        lines = [m.get(x, ["", 0]) for m in markers]
        rows.append(dict(first=x, last=y-1, times=times, lines=lines,
                         pressure=lines[1][1] > 21 >= lines[0][1] and None not in times))
    return rows


def compare(old, new, out):
    edits = [read_edit(path) for path in (old, new)]
    rows = compare_rows(*edits)
    out.mkdir(parents=True)
    for side, folder in zip(["a", "b"], [old, new]):
        shutil.copyfile(folder / "bili.mp4", out / (side + ".mp4"))
    f.write(out / "rows.json", rows)
    payload = dict(rows=rows, cuts=[[s[2] for s in t["spans"][1:]] for t in edits])
    page = (f.ROOT / "compare.html").read_text(encoding="utf-8")
    (out / "index.html").write_text(
        page.replace("/*DATA*/", json.dumps(payload).replace("<", r"\u003c")), encoding="utf-8")


def inspect_plan(plan, duration, platforms):
    spans, cues, total = f.compile_plan(plan, duration, platforms)
    words = plan["words"]
    proposals, joins, pressure = [], [], []
    for (a, b, zh, en), (start, end, *_) in zip(plan["captions"], cues):
        original = "".join(w[0] for w in words[a:b+1]).strip()
        if original != zh:
            proposals.append([a, b, original, zh])
        if len(en) > 21 * (end-start) or len(zh) > 9 * (end-start):
            pressure.append([a, b, start, end])
    previous, cursor = -1, 0
    for (a, b), (x, y, at) in zip(plan["keep"], spans):
        if previous >= 0 or a or x:
            joins.append(dict(at=at, source=[cursor, x], omitted=list(range(previous+1, a))))
        previous, cursor = b, y
    if previous+1 < len(words) or cursor < duration:
        joins.append(dict(at=total, source=[cursor, duration],
                          omitted=list(range(previous+1, len(words)))))
    return dict(duration=total, listen=joins, correction_candidates=proposals, reading_review=pressure)


def frames(folder, out, groups=6):
    if not 1 <= groups <= 24:
        raise ValueError("Use 1 to 24 intervals")
    total = read_edit(folder)["duration"]
    out.mkdir(parents=True)
    samples = []
    for i in range(groups):
        for j in range(3):
            t = (i + (j + .5) / 3) * total / groups
            name = f"{i+1:02d}-{j+1}.jpg"
            f.ff("-ss", t, "-i", folder / "bili.mp4", "-frames:v", 1,
                 "-vf", "scale=640:-2", "-map_metadata", -1, out / name)
            if (out / name).is_file():
                samples.append(dict(group=i+1, seconds=round(t, 4), file=name))
    f.write(out / "frames.json", samples)
    cards = "".join(f'<figure><img src="{s["file"]}"><figcaption>{s["group"]:02d} · '
                    f'{s["seconds"]:.3f} s</figcaption></figure>' for s in samples)
    page = ('<!doctype html><meta charset=utf-8><title>FrameFlow · 选帧</title>'
            '<style>body{font:18px system-ui;margin:4%;background:#101517;color:white}'
            'main{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem}'
            'figure{margin:0}img{width:100%}</style><h2>分段选帧 · 剪后秒数</h2>'
            '<p>这些图含字幕。选时间回原画面复查，表情、隐私或裁切不合适可以整组跳过。</p>'
            '<main>' + cards + '</main>')
    (out / "index.html").write_text(page, encoding="utf-8")


def stamp(sec):
    hours, tail = divmod(round(sec*1000), 3600000)
    mins, tail = divmod(tail, 60000)
    return f"{hours:02d}:{mins:02d}:{tail//1000:02d},{tail%1000:03d}"


def chapters(t, entries):
    clock = dict(t["clock"])
    last, rows = -1, []
    for word, title in entries:
        if (type(word) != int or word not in clock or word <= last
                or not isinstance(title, str) or not title.strip() or "\n" in title):
            raise ValueError("Chapter needs an increasing kept word ID and a one-line title")
        last = word
        rows.append([clock[word], title])
    return rows


def audio_id(path):
    return f.run("ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0",
                 "-c", "copy", "-f", "hash", "-hash", "sha256", "-").strip()


def podcast(folder, out, entries=None):
    t = read_edit(folder)
    rows = chapters(t, entries if entries is not None else
                    [[i, row[2]] for (i, _), row in zip(t["ids"], t["captions"])])
    out.mkdir(parents=True)
    src = folder / "bili.mp4"
    f.ff("-i", src, "-map", "0:a:0", "-c:a", "copy", "-map_metadata", -1, out / "listen.m4a")
    if audio_id(src) != audio_id(out / "listen.m4a"):
        raise ValueError("Audio payload differs")
    f.write(out / "chapters.json", rows)
    notes = "".join(f"{stamp(t)}  {title}\n" for t, title in rows)
    (out / "shownotes.txt").write_text(notes, encoding="utf-8")
    shutil.copyfile(folder / "bili.jpg", out / "video.jpg")
    f.ff("-i", folder / "bili.jpg", "-vf", "crop=min(iw\\,ih):min(iw\\,ih)",
         "-frames:v", 1, "-map_metadata", -1, out / "square-proof.jpg")


def draft(source, folder, out):
    import pyJianYingDraft as jy
    t = read_edit(folder)
    if f.digest(source) != t["source"]:
        raise ValueError("Draft source differs")
    out.mkdir(parents=True)
    root = jy.DraftFolder(str(out.resolve()))
    material = jy.VideoMaterial(str(source.resolve()))
    script = root.create_draft("Edit", material.width, material.height, fps=30)
    track = script.append_track(jy.TrackSpec(jy.TrackType.video, "Camera"))
    for (x, y, at), speed in zip(t["spans"], t["rates"], strict=True):
        start, end = round(1e6*x), round(1e6*y)
        src = jy.Timerange(start, end-start)
        script.add_segment(jy.VideoSegment(material, jy.Timerange(round(at*1e6), round((end-start)/speed)),
                                           source_timerange=src, speed=speed), track)
    subs = out / "captions.srt"
    subs.write_text("".join(f"{i}\n{stamp(x)} --> {stamp(y)}\n{zh}\n\n"
                            for i, (x, y, zh, _) in enumerate(t["captions"], 1)), encoding="utf-8")
    script.import_srt(str(subs.resolve()), "Subtitles")
    script.save()
    root.load_template("Edit")


def dimensions(path):
    info = json.loads(f.run("ffprobe", "-v", "error", "-select_streams", "V:0",
                            "-show_streams", "-of", "json", path))["streams"][0]
    return info["width"], info["height"]


def audit(folder, out, previous=None):
    t = read_edit(folder)
    posts = f.read(folder / "posts.json")
    platforms = f.read(f.DEFAULT)
    if sorted(p["id"] for p in posts) != sorted(platforms):
        raise ValueError("Expected one package for each known platform")
    data, sound = {}, None
    for post in posts:
        key = post["id"]
        video = folder / (key+".mp4")
        cover = folder / (key+".jpg")
        wh = dimensions(video)
        f.check_streams(video, t["duration"])
        if (dimensions(cover) != wh
                or (wh[0] < wh[1]) != (post["layout"] == "portrait")):
            raise ValueError(f"Check duration and framing for {key}")
        audio = audio_id(video)
        if sound and audio != sound:
            raise ValueError(f"Check audio for {key}")
        sound = audio
        data[key] = {ext: f.digest(folder / (key+"."+ext)) for ext in ("mp4","ass","jpg")}
        data[key]["post"] = signature(post)
    before = f.read(previous)["files"] if previous else {}
    changed = {k:[x for x in data[k] if data[k][x] != before.get(k, {}).get(x)] for k in data}
    f.write(out, dict(files=data, audio=sound, changed=changed, visual_review="manual"))


def demo(out):
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp)/"test.mp4"
        f.ff("-f", "lavfi", "-i", "testsrc2=size=960x540:rate=30:duration=6",
             "-f", "lavfi", "-i", "sine=frequency=330:duration=6",
             "-c:v", "libx264", "-c:a", "aac", src)
        plan = f.read(f.ROOT / "examples/demo.json")
        plan["source_sha256"] = f.digest(src)
        plan.update(rates=[1, 1.25], protect=[[3, 4, "Keep both formats together"]])
        full = copy.deepcopy(plan)
        full.update(keep=[[0,6]], rates=[1])
        full["captions"].insert(1, [2, 2, "嗯", "Um"])
        for name, edit in [("original", full), ("edit", plan)]:
            f.render(src, edit, out/name, f.read(f.DEFAULT), 360)
            f.write(out/(name+".json"), edit)
        shutil.copyfile(src, out/"test.mp4")
    compare(out/"original", out/"edit", out/"compare")
    frames(out/"edit", out/"frames", 3)
    podcast(out/"edit", out/"podcast", [[0, "一条横拍"], [3, "三竖三横"]])
    audit(out/"original", out/"before.json")
    audit(out/"edit", out/"after.json", out/"before.json")
    from desk.workbench import bench
    for heading, folder in (("Original", "original"), ("Edit", "edit")):
        f.write(out/(folder+"-review.json"), dict(
            project="demo", title=heading, media=folder+"/yt.mp4",
            timeline=folder+"/timeline.json", actions=[
                dict(id="pointer", kind="click", start={"word": 3}, hit=2.3, end=3.3,
                     target=[.62, .42], zoom=1.5, bend=.15, sound=True)
            ]))
        opts = [str(out/(folder+"-review.json")), "--out", str(out/"desk"), "--message", heading]
        if folder == "edit":
            opts.extend(["--base", next((out/"desk").glob("v*/review.json")).parent.name])
        bench(argparse.ArgumentParser(), opts)
    shutil.copyfile(f.ROOT/"examples/start.html", out/"index.html")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    if sys.argv[1:2] in (["bench"], ["compose"]):
        from desk.workbench import bench
        from desk.shot_render import compose
        cmd = sys.argv[1]
        return {"bench": bench, "compose": compose}[cmd](
            argparse.ArgumentParser(prog=f"{cli.prog} {cmd}"), sys.argv[2:])
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("bench", help="Review one local master and import versioned notes")
    sub.add_parser("compose", help="Render a reviewed motion plan or a short excerpt")
    for name, fields in {
        "demo": "out", "compare": "old new out", "frames": "folder out",
        "podcast": "folder out", "audit": "folder out", "draft": "source folder out",
        "inspect": "source plan out"
    }.items():
        parser = sub.add_parser(name)
        for field in fields.split():
            parser.add_argument(field, type=Path)
        if name == "audit":
            parser.add_argument("--previous", type=Path)
        if name == "frames":
            parser.add_argument("--groups", type=int, default=6)
        if name == "podcast":
            parser.add_argument("--chapters", type=Path)
        if name == "inspect":
            parser.add_argument("--platforms", type=Path, default=f.DEFAULT)
    a = cli.parse_args()
    if a.command == "inspect":
        plan = f.read(a.plan)
        if plan["source_sha256"] != f.digest(a.source):
            raise ValueError("Source hash mismatch")
        f.write(a.out, inspect_plan(plan, f.probe(a.source), f.read(a.platforms)))
    elif a.command == "demo":
        demo(a.out)
    elif a.command == "compare":
        compare(a.old, a.new, a.out)
    elif a.command == "frames":
        frames(a.folder, a.out, a.groups)
    elif a.command == "podcast":
        podcast(a.folder, a.out, f.read(a.chapters) if a.chapters else None)
    elif a.command == "audit":
        audit(a.folder, a.out, a.previous)
    elif a.command == "draft":
        draft(a.source, a.folder, a.out)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, ImportError, KeyError, IndexError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"FrameFlow: {exc}")
