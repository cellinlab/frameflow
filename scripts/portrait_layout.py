"""Plan or apply adaptive 16:9 to 9:16 layouts on one locked edit. Local files only."""
import argparse
import json
import math
import re
import statistics
import subprocess
import tempfile
from pathlib import Path

HZ = 4


def detect(samples, enter=.68, leave=.62):
    """Backdate a confirmed approach. Hold through brief gaps, flag long gaps separately."""
    if not 0 < leave < enter <= 1:
        raise ValueError("require 0 < leave < enter <= 1")
    spans = []
    high = low = missing = 0
    start = None
    for i, ratio in enumerate(samples):
        if ratio is None:
            high = low = 0
            missing += 1
            if missing >= 2 * HZ and start is not None:
                spans.append([start / HZ, (i + 1) / HZ])
                start = None
            continue
        missing = 0
        if start is None:
            high = high + 1 if ratio >= enter else 0
            if high >= HZ:
                start = i + 1 - high
                high = 0
        else:
            low = low + 1 if ratio < leave else 0
            if low >= 3:
                spans.append([start / HZ, (i + 1) / HZ])
                start = None
                low = 0
    if start is not None:
        spans.append([start / HZ, len(samples) / HZ])
    return spans


def video(path):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "V:0", "-show_streams",
        "-of", "json", str(path.resolve(strict=True))
    ]))["streams"][0]
    if data.get("sample_aspect_ratio", "1:1") not in ("1:1", "N/A"):
        raise ValueError("先转换为方形像素")
    if any(x.get("rotation", 0) for x in data.get("side_data_list", [])):
        raise ValueError("先应用旋转")
    return data


def scan(path, enter, leave):
    info = video(path)
    if info["width"] * 9 != info["height"] * 16:
        raise ValueError("需要已正确旋转、无黑边的 16:9 横片")
    with tempfile.TemporaryDirectory() as tmp:
        binary = str(Path(tmp) / "boxes")
        subprocess.run(["swiftc", "-O", str(Path(__file__).with_name("face_boxes.swift")),
                        "-o", binary], check=True)
        with subprocess.Popen([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-hwaccel", "videotoolbox",
            "-i", str(path.resolve()), "-map", "0:V:0", "-vf", f"fps={HZ},scale=512:288",
            "-pix_fmt", "rgba", "-f", "rawvideo", "-"
        ], stdout=subprocess.PIPE) as pipe:
            try:
                rows = subprocess.check_output([binary], stdin=pipe.stdout).splitlines()
            finally:
                pipe.stdout.close()
            if pipe.wait():
                raise ValueError("原片解码未完成")
    ratios = []
    for row in rows:
        faces = [w for x, w, p in json.loads(row) if p >= .55 and .3 < x < .7]
        # Width of the 9:16 crop divided by the full 16:9 width.
        ratios.append(faces[0] / (81 / 256) if len(faces) == 1 else None)
    good = [r for r in ratios if r is not None]
    if not good:
        raise ValueError("未可靠检测到单人，请回看原片")
    duration = float(info["duration"])
    if abs(len(rows) / HZ - duration) > 1 / HZ:
        raise ValueError("采样时长与片长不匹配")
    spans = detect(ratios, enter, leave)
    for span in spans:
        span[1] = min(duration, span[1])
    return dict(duration=duration, hz=HZ, enter=enter, leave=leave,
                median=statistics.median(good), peak=max(good),
                review_seconds=[i / HZ for i, r in enumerate(ratios) if r is None],
                center=spans, cards=[])


def layout(width, height, reserved=0):
    limit = min(1060, 1920 - reserved - 644 - 90)
    scale = min(1016 / width, limit / height)
    w, h = (max(2, 2 * round(n * scale / 2)) for n in (width, height))
    top = min(656, reserved + 2 * round((1920 - reserved - 644 - h - 90) / 4))
    return dict(top=top, x=(1080 - w) // 2, y=top + 644, w=w, h=h)


def gate(a, b, duration):
    if not all(type(n) in (float, int) and math.isfinite(n) for n in (a,b,duration)) or not 0 <= a < b <= duration:
        raise ValueError("剪后区间越界")
    return f"gte(t,{a})*lt(t,{b})"


def windows(plan):
    # Cards take priority. Avoid a one-frame flash between touching intervals.
    spans = sorted(plan["center"] + [[c["a"], c["b"]] for c in plan["cards"]])
    merged = []
    for a, b in spans:
        gate(a, b, plan["duration"])
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def background(base):
    path = base / "portrait-background.mp4"
    if not path.is_file():
        raise ValueError("需要同目录的 portrait-background.mp4 动态背景")
    meta = video(path)
    if meta["width"] * 16 != meta["height"] * 9 or float(meta.get("duration", 0)) <= 0:
        raise ValueError("背景需要可循环的 9:16 视频")
    return path


def header_space(meta):
    if (meta["width"] != 1080 or not 0 < meta["height"] <= 640 or meta["height"] % 2
            or meta["avg_frame_rate"] != "30/1" or float(meta.get("duration", 0)) <= 0
            or not meta["pix_fmt"].startswith(("yuva", "gbrap", "rgba", "argb", "bgra", "abgr"))):
        raise ValueError("顶部动画需要 1080 宽、偶数高且不超过 640、30 fps、带透明通道的视频")
    return meta["height"] + 16


def apply(plan, portrait, wide, output, base, header=None):
    # Reserve the same space through every transition. Composite only once.
    reserved = header_space(video(header)) if header is not None else 0
    duration = plan["duration"]
    source, inset = video(portrait), video(wide)
    if (source["width"], source["height"]) != (1080, 1920) or inset["width"] * 9 != inset["height"] * 16:
        raise ValueError("需要 1080×1920 竖片和 16:9 横片")
    for v in (source, inset):
        if abs(float(v["duration"]) - duration) > .0334 or v["avg_frame_rate"] != "30/1":
            raise ValueError("需要同一剪口的 30fps 成片")
    cmd = ["ffmpeg", "-nostdin", "-n", "-v", "error", "-xerror", "-i",
           str(portrait.resolve()), "-i", str(wide.resolve())]
    cards = []
    previous = 0
    for card in sorted(plan["cards"], key=lambda c: c["a"]):
        a, b = card["a"], card["b"]
        if a < previous:
            raise ValueError("配图时间重叠")
        previous = b
        if not re.fullmatch(r"[a-zA-Z0-9_-]+[.](png|jpg|jpeg)", card["image"]):
            raise ValueError("请使用同目录 PNG/JPG 简单文件名")
        image = (base / card["image"]).resolve(strict=True)
        if image.parent != base.resolve():
            raise ValueError("配图必须在计划目录内")
        info = video(image)
        cmd.extend(["-i", str(image)])
        cards.append((gate(a, b, duration), layout(info["width"], info["height"], reserved)))
    spans = windows(plan)
    if not spans:
        raise ValueError("没有需要重排的区间")
    cmd.extend(["-stream_loop", "-1", "-i", str(background(base).resolve())])
    y = "656" + "".join(f"+({d['top']}-656)*{g}" for g, d in cards)
    graph = [
        f"[{len(cards)+2}:v]fps=30,scale=1080:1920,setsar=1,setpts=PTS-STARTPTS[base]",
        "[1:v]setpts=PTS-STARTPTS,scale=1080:608,setsar=1[wide]",
        f"[base][wide]overlay=x=0:y='{y}':shortest=1[p0]",
    ]
    for i, (g, d) in enumerate(cards):
        graph.extend([
            f"[{i+2}:v]scale={d['w']}:{d['h']}:flags=lanczos,setsar=1[img{i}]",
            f"[p{i}][img{i}]overlay=x={d['x']}:y={d['y']}:enable='{g}'[p{i+1}]",
        ])
    # Fade the complete inset together, leaving the original audio untouched.
    graph.append(f"[p{len(cards)}]format=yuva420p,split={len(spans)}" +
                 "".join(f"[s{i}]" for i in range(len(spans))))
    graph.append("[0:v]setpts=PTS-STARTPTS[v0]")
    for i, (a, b) in enumerate(spans):
        fade = min(.23, (b - a) / 3)
        effects = ["null"]
        if a > 0:
            effects.append(f"fade=in:st={a}:d={fade}:alpha=1")
        if b < duration:
            effects.append(f"fade=out:st={b-fade}:d={fade}:alpha=1")
        graph.extend([f"[s{i}]" + ",".join(effects) + f"[f{i}]",
                      f"[v{i}][f{i}]overlay=enable='{gate(a,b,duration)}'[v{i+1}]"])
    result = f"[v{len(spans)}]"
    if header is not None:
        cmd.extend(["-stream_loop", "-1", "-i", str(header.resolve())])
        graph.extend([f"[{len(cards)+3}:v]setpts=PTS-STARTPTS[header]",
                      f"{result}[header]overlay=0:0:shortest=1[final]"])
        result = "[final]"
    subprocess.run(cmd + ["-filter_complex", ";".join(graph), "-map", result,
                          "-map", "0:a:0", "-map_metadata", "-1", "-map_chapters", "-1",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                          "-c:a", "copy", "-movflags", "faststart", str(output.resolve())], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="job", required=True)
    measure = subs.add_parser("scan")
    measure.add_argument("clean", type=Path)
    measure.add_argument("--enter", type=float, default=.68)
    measure.add_argument("--leave", type=float, default=.62)
    render = subs.add_parser("apply")
    for name in ("plan", "portrait", "wide", "output"):
        render.add_argument(name, type=Path)
    render.add_argument("--header", type=Path, help="可循环的透明顶部动画，两路输入均不含角标")
    args = parser.parse_args()
    if args.job == "scan":
        print(json.dumps(scan(args.clean, args.enter, args.leave), indent=2))
    else:
        apply(json.loads(args.plan.read_text()), args.portrait, args.wide, args.output, args.plan.parent, args.header)


if __name__ == "__main__":
    main()
