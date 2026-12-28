"""Frame-addressed local compositing. Keep the approved primary timing and audio."""

import base64
import math
import os
import subprocess
import tempfile
import wave
from contextlib import ExitStack, contextmanager
from functools import lru_cache
from pathlib import Path

from .review_io import digest, new_folder, probe, protected, read, require, write
from .shot_motion import clip_time, ease, pose
from .workbench import input_files, load, versions


def ff(*args):
    return [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-xerror",
        "-n",
        *args,
    ]


def source(path):
    return ["-protocol_whitelist", "file", "-i", path]


@contextmanager
def frames(path, info, first, fps, size):
    """Seek to an integral second before the requested window, then sample the output clock."""
    from PIL import Image

    offset = max(0, first // fps - 1)
    dim = max(size)
    factor = min(1, dim * 1.5 / max(info["width"], info["height"]))
    w, h = [max(2, round(v * factor / 2) * 2) for v in (info["width"], info["height"])]
    filt = f"fps={fps}:round=near,trim=start_frame={first - offset * fps},setpts=PTS-STARTPTS,scale={w}:{h}:flags=lanczos"
    cmd = ff(
        "-ss",
        str(offset),
        *source(path),
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        filt,
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "pipe:1",
    )
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    current, image = first - 1, None

    def fetch(frame):
        nonlocal current, image
        require(frame >= current, "操作素材必须向前播放")
        while current < frame:
            raw = proc.stdout.read(w * h * 3)
            require(len(raw) == w * h * 3, f"素材在第 {current + 1} 帧提前结束")
            image = Image.frombytes("RGB", (w, h), raw)
            current += 1
        return image

    try:
        yield fetch
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()


def place(dst, im, box, cover, aim, zoom=1):
    from PIL import Image

    x, y, w, h = box
    k = (max if cover else min)(w / im.width, h / im.height) * zoom
    a, b = im.size

    def pos(n, m, x):
        return (n - m) / 2 if m <= n else max(n - m, min(0, n / 2 - m * x))

    u, v = pos(w, a * k, aim[0]), pos(h, b * k, aim[1])
    # Crop before resampling so a push-in does not allocate a giant intermediate.
    l, t = max(0, round(u)), max(0, round(v))
    r, d = min(w, round(u + a * k)), min(h, round(v + b * k))
    area = (
        max(0, (l - u) / k),
        max(0, (t - v) / k),
        min(a, (r - u) / k),
        min(b, (d - v) / k),
    )
    dst.paste(
        im.resize((r - l, d - t), Image.Resampling.BICUBIC, box=area), (x + l, y + t)
    )
    return lambda px, py: (x + u + px * a * k, y + v + py * b * k)


@lru_cache(maxsize=30)
def font(px):
    from PIL import ImageFont

    for p in (
        os.environ.get("FRAMEFLOW_VIDEO_FONT"),
        Path.home() / "Library/Fonts/SourceHanSansSC-Medium.otf",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ):
        if p and Path(p).is_file():
            return ImageFont.truetype(str(p), size=px)
    raise ValueError("请用 FRAMEFLOW_VIDEO_FONT 指定支持文稿的字体文件")


def title(draw, size, xy, text, color):
    if not text:
        return
    w, h = size
    px = max(12, round(min(size) * 0.047))
    face = font(px)
    lines = []
    for line in text.splitlines():
        start = ""
        for char in line:
            if draw.textlength(start + char, font=face) > w * 0.9:
                lines.append(start)
                start = ""
            start += char
        lines.append(start)
    require(len(lines) <= 4, "文字过密，请重新断句")
    label = "\n".join(lines)
    box = draw.multiline_textbbox((0, 0), label, font=face, spacing=5, align="center")
    ww, hh = box[2] - box[0], box[3] - box[1]
    x = max(10, min(w - ww - 10, w * xy[0] - ww / 2))
    y = max(8, min(h - hh - 8, h * xy[1] - hh / 2))
    draw.rounded_rectangle(
        (x - 9, y - 7, x + ww + 9, y + hh + 7), radius=6, fill=(12, 29, 32, 220)
    )
    draw.multiline_text(
        (x - box[0], y - box[1]),
        label,
        font=face,
        spacing=5,
        align="center",
        fill=color,
    )


def paint(master, insert, cfg, shot, t, caption):
    from PIL import Image, ImageDraw

    w, h = cfg["size"]
    dst = Image.new("RGB", (w, h), "#112624")
    zoom, x, y = pose(shot, t) if shot else (1, 0, 0)
    aim = shot["target"] if shot and shot["zoom"] > 1 else cfg["focus"]
    project = place(
        dst,
        insert or master,
        (0, 0, w, h),
        not insert and cfg["fit"] == "cover",
        aim,
        zoom,
    )
    if insert and cfg["pip"]:
        box = [round(f * k) for f, k in zip(cfg["pip"], [w, h, w, h])]
        place(dst, master, box, True, cfg["focus"])
    draw = ImageDraw.Draw(dst, "RGBA")
    if shot:
        kind = shot["kind"]
        px, py = project(x, y)
        delta = t - shot["hit"]
        r = min(w, h) / 36
        if kind in ("click", "drag", "focus") and abs(delta) < 0.32:
            tx, ty = project(*shot["target"])
            radius = r * (1 + abs(delta) * 4)
            draw.ellipse(
                (tx - radius, ty - radius, tx + radius, ty + radius),
                outline=(255, 189, 68, round(255 * (1 - abs(delta) / 0.32))),
                width=max(2, round(r * 0.21)),
            )
        if kind in ("click", "drag"):
            r *= 1 - 0.16 * math.exp(-((delta / 0.075) ** 2))
            pts = [
                (px + i * r, py + j * r)
                for i, j in [(0, 0), (0.35, 1.48), (0.69, 0.92), (1.3, 0.74), (0, 0)]
            ]
            draw.polygon(pts, fill="white")
            draw.line(pts, fill="#13292c", width=max(2, round(r * 0.14)), joint="curve")
        label = shot["label"]
        if kind == "type":
            label = label[
                : math.ceil(
                    ease((t - shot["start"]) / (shot["hit"] - shot["start"]))
                    * len(label)
                )
            ]
        title(draw, (w, h), (0.5, 0.12), label, "#f4c565")
    title(draw, (w, h), cfg["caption_pos"], caption, "white")
    return dst


def sounds(actions, start, end, path):
    """Sparse non-musical button transients, keys and filtered movement noise at 48 kHz."""
    import random
    from array import array

    taps = []
    for a in actions:
        if not a["sound"] or a["kind"] == "show":
            continue
        kind = a["kind"]
        if kind == "type":
            n = max(1, min(len(a["label"]), 24))
            for j in range(n):
                lo, hi = 0.0, 1.0
                for _ in range(20):
                    mid = (lo + hi) / 2
                    if ease(mid) < j / n:
                        lo = mid
                    else:
                        hi = mid
                taps.append((a["start"] + hi * (a["hit"] - a["start"]), "key", a["id"]))
        elif kind in ("drag", "focus"):
            taps.append(((a["start"] + a["hit"]) / 2, "move", a["id"]))
            if kind == "drag":
                taps.append((a["hit"], "tap", a["id"]))
        else:
            taps.append((a["hit"], "tap", a["id"]))
    first, stop = round(start * 48000), round(end * 48000)
    chosen = []
    for at, kind, identifier in sorted(taps):
        pos = round(at * 48000)
        n = {"key": 1152, "tap": 2016, "move": 8640}[kind]
        if pos < stop and pos + n > first:
            chosen.append((pos, n, kind, identifier))
    if chosen:
        with wave.open(str(path), "wb") as f:
            f.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
            cursor = first
            for pos, n, kind, identifier in chosen:
                while cursor < pos:
                    step = min(48000, pos - cursor)
                    f.writeframesraw(bytes(2 * step))
                    cursor += step
                rng = random.Random(identifier + str(pos))
                samples = array("h")
                noise = 0.0
                for i in range(n):
                    x = i / n
                    noise = 0.83 * noise + 0.17 * rng.uniform(-1, 1)
                    if kind == "move":
                        amp = noise * 0.14 * math.sin(math.pi * x) ** 2
                    else:
                        amp = (
                            (
                                rng.uniform(-0.6, 0.6)
                                + math.sin((0.32 if kind == "key" else 0.21) * i)
                            )
                            * math.exp(-6 * x)
                            * 0.062
                        )
                    if cursor <= pos + i < stop:
                        samples.append(round(32767 * amp))
                f.writeframesraw(samples.tobytes())
                cursor += len(samples)
            while cursor < stop:
                step = min(48000, stop - cursor)
                f.writeframesraw(bytes(2 * step))
                cursor += step
    return [dict(at=(pos - first) / 48000, kind=k, id=i) for pos, n, k, i in chosen]


def proof_frame(doc, files, t, path):
    """Rebuild the reviewed composition, never take a still from a different crop."""
    from PIL import Image

    from .review_clock import media_info

    cfg = doc["layout"]
    fps = cfg["fps"]
    frame = int(t * fps)
    shot = next((s for s in doc["actions"] if s["start"] <= t < s["end"]), None)
    overlay = None
    with frames(files["media"], doc["clock"], frame, fps, cfg["size"]) as main:
        image = main(frame)
    if shot and "clip" in shot:
        p = files["insert"]
        if cfg.get("still"):
            with Image.open(p) as im:
                overlay = im.convert("RGB")
        else:
            n = int(clip_time(shot, t) * fps)
            with frames(p, media_info(p), n, fps, cfg["size"]) as video:
                overlay = video(n)
    cue = next((c for c in doc["clock"]["cues"] if c["at"] <= t < c["end"]), None)
    result = paint(
        image, overlay, cfg, shot, t, cue["zh"] if cue and cfg["subtitle"] else ""
    )
    result.thumbnail((960, 960))
    result.save(path, quality=92)


def picture(out, doc, files, first, last, *, burn):
    from PIL import Image

    from .review_clock import media_info

    cfg = doc["layout"]
    w, h = cfg["size"]
    fps = cfg["fps"]
    cmd = ff(
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{w}x{h}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-crf",
        "15",
        "-preset",
        "veryfast",
        out,
    )
    clips = doc["actions"]
    cues = doc["clock"]["cues"]
    si = ci = 0
    with ExitStack() as resources:
        master = resources.enter_context(
            frames(files["media"], doc["clock"], first, fps, (w, h))
        )
        sub = resources.enter_context(ExitStack())
        still = None
        if cfg.get("still"):
            with Image.open(files["insert"]) as im:
                still = im.convert("RGB")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            stream = None
            for frame in range(first, last):
                t = frame / fps
                while si < len(clips) and t >= clips[si]["end"]:
                    si += 1
                    sub.close()
                    stream = None
                s = clips[si] if si < len(clips) and clips[si]["start"] <= t else None
                overlay = None
                if s and "clip" in s:
                    if still:
                        overlay = still
                    else:
                        pos = math.floor(clip_time(s, t) * fps + 0.000001)
                        if stream is None:
                            info = media_info(files["insert"])
                            stream = sub.enter_context(
                                frames(files["insert"], info, pos, fps, (w, h))
                            )
                        overlay = stream(pos)
                while ci < len(cues) and t >= cues[ci]["end"]:
                    ci += 1
                text = (
                    cues[ci]["zh"]
                    if burn and ci < len(cues) and t >= cues[ci]["at"]
                    else ""
                )
                img = paint(master(frame), overlay, cfg, s, t, text)
                proc.stdin.write(img.tobytes())
            proc.stdin.close()
            require(proc.wait() == 0, "编码失败")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def mux(out, video, media, first, last, fps, *, voice, fx):
    args = ff("-i", video)
    use = voice or fx
    if voice:
        args += ["-ss", str(first / fps), *source(media)]
    if fx:
        args += ["-i", out / "effects.wav"]
    if voice and fx:
        args += [
            "-filter_complex",
            "[1:a:0][2:a:0]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.96:latency=1[m]",
            "-map",
            "0:v:0",
            "-map",
            "[m]",
        ]
    elif use:
        args += ["-map", "0:v:0", "-map", "1:a:0"]
    if use:
        args += ["-ar", "48000", "-c:a", "aac", "-aac_coder", "fast", "-b:a", "160k"]
    args += ["-c:v", "copy"]
    subprocess.run(
        [
            *args,
            "-t",
            str((last - first) / fps),
            "-movflags",
            "+faststart",
            out / "video.mp4",
        ],
        check=True,
        cwd=out,
        timeout=max(30, 4 * (last - first) / fps),
    )


def captions(cues, out, start, end):
    def stamp(s):
        h, rem = divmod(round(s * 1000), 3600000)
        m, rem = divmod(rem, 60000)
        return f"{h:02d}:{m:02d}:{rem // 1000:02d},{rem % 1000:03d}"

    rows = []
    for c in cues:
        a, b = max(start, c["at"]), min(end, c["end"])
        if b - a >= 0.001:
            rows.append(
                f"{len(rows) + 1}\n{stamp(a - start)} --> {stamp(b - start)}\n{c['zh']}\n"
            )
    if rows:
        (out / "zh.srt").write_text("\n".join(rows), encoding="utf8")
    return len(rows)


def draft(out, cfg, first, last, count):
    import pyJianYingDraft as jy

    from .draft import save_identity

    root = jy.DraftFolder(str(out))
    fps = cfg["fps"]
    period = round((last - first) * 1e6 / fps)
    timeline = root.create_draft("Jianying", *cfg["size"], fps=fps)
    tracks = []
    for file, label in [
        ("picture.mp4", "Picture"),
        ("voice.wav", "Voice"),
        ("effects.wav", "Actions"),
    ]:
        if not (out / file).is_file():
            continue
        video = file.endswith(".mp4")
        material = (jy.VideoMaterial if video else jy.AudioMaterial)(str(out / file))
        require(abs(material.duration - period) <= 2000, "草稿源轨时长偏差")
        track = timeline.append_track(
            jy.TrackSpec(jy.TrackType.video if video else jy.TrackType.audio, label)
        )
        segment = jy.VideoSegment if video else jy.AudioSegment
        timeline.add_segment(
            segment(material, jy.Timerange(0, min(period, material.duration))), track
        )
        tracks.append(file)
    if count:
        timeline.import_srt(str(out / "zh.srt"), "Caption")
    timeline.save()
    save_identity(out / "Jianying", "FrameFlow · " + out.name)
    root.load_template("Jianying")
    data = read(out / "Jianying/draft_content.json")
    paths = {
        Path(m["path"]) for k in ("videos", "audios") for m in data["materials"][k]
    }
    require(
        paths == {out / f for f in tracks} and all(p.is_file() for p in paths),
        "草稿媒体引用变化",
    )
    require(
        sum(len(t["segments"]) for t in data["tracks"] if t["type"] == "text") == count,
        "草稿字幕条数变化",
    )
    return tracks


def compose(parser, argv):
    parser.add_argument("directory", type=Path)
    parser.add_argument("--base", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--range", nargs=2, type=float, metavar=("START", "END"))
    parser.add_argument("--jianying", action="store_true")
    parser.add_argument("--portable", action="store_true")
    parser.add_argument("--editable", action="store_true")
    parser.add_argument("--mute-fx", action="store_true")
    args = parser.parse_args(argv)
    root = protected(args.directory)
    history = versions(root)
    require(
        history and history[-1].name == args.base,
        "请先审阅当前版本，旧预览不能直接导出",
    )
    doc = load(history[-1])
    cfg = doc["layout"]
    info = doc["clock"]
    require(info["video"], "听版可独立审片，不可当作画面导出")
    files = input_files(root, doc["plan"])
    for key in ("media", "insert"):
        if key not in files or key == "insert" and cfg.get("still"):
            continue
        s = next(s for s in probe(files[key])["streams"] if s["codec_type"] == "video")
        require(
            s.get("color_transfer") not in ("arib-std-b67", "smpte2084")
            and s.get("color_primaries") != "bt2020"
            and s.get("sample_aspect_ratio", "1:1") in ("1:1", "N/A")
            and not any(d.get("rotation", 0) for d in s.get("side_data_list", [])),
            "先明确色彩转换、旋转或非方形像素，再生成 SDR 试片",
        )
    fps = cfg["fps"]
    a, b = args.range or (0, info["seconds"])
    require(0 <= a < b <= info["seconds"] + 0.001, "试片范围越界")
    first, last = round(a * fps), round(b * fps)
    require(last > first, "试片不足一帧")
    if args.editable:
        from .shot_pack import selection

        excerpt = selection(doc, first, last, args.mute_fx)
    out = new_folder(args.out)
    start, end = first / fps, last / fps
    report = dict(
        version=args.base,
        frames=[first, last],
        fps=fps,
        size=cfg["size"],
        source=doc["stamps"],
        clock="master",
        audio=info["sound"],
        partial=bool(args.range),
    )
    report["captions"] = captions(info["cues"], out, start, end)
    report["fx"] = (
        [] if args.mute_fx else sounds(doc["actions"], start, end, out / "effects.wav")
    )
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        raw = out / "picture.mp4" if args.jianying else Path(tmp) / "picture.mp4"
        picture(
            raw,
            doc,
            files,
            first,
            last,
            burn=False if args.jianying else cfg["subtitle"],
        )
        preview = raw
        if args.jianying and cfg["subtitle"] and report["captions"]:
            preview = Path(tmp) / "preview.mp4"
            picture(preview, doc, files, first, last, burn=True)
        mux(
            out,
            preview,
            files["media"],
            first,
            last,
            fps,
            voice=info["sound"],
            fx=bool(report["fx"]),
        )
    movie = out / "video.mp4"
    if args.jianying:
        if info["sound"]:
            samples = round((end - start) * 48000)
            subprocess.run(
                ff(
                    "-ss",
                    str(start),
                    *source(files["media"]),
                    "-map",
                    "0:a:0",
                    "-af",
                    f"aresample=48000,apad,atrim=end_sample={samples}",
                    out / "voice.wav",
                ),
                check=True,
            )
        report["draft"] = draft(out, cfg, first, last, report["captions"])
    streams = probe(movie)["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    require(
        int(video["nb_frames"]) == last - first
        and [video["width"], video["height"]] == cfg["size"],
        "实导画幅或帧数不符",
    )
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    require(
        bool(audio) == bool(info["sound"] or report["fx"])
        and (not audio or abs(float(audio["duration"]) - (end - start)) <= 0.055),
        "声音缺失或时长不符",
    )
    subprocess.run(ff(*source(movie), "-f", "null", "-"), check=True)
    if cfg["cover"] is not None and start <= cfg["cover"] < end:
        subprocess.run(
            ff(
                "-ss",
                str(cfg["cover"] - start),
                *source(movie),
                "-frames:v",
                "1",
                out / "cover.jpg",
            ),
            check=True,
        )
        require((out / "cover.jpg").exists(), "封面时间未解出画面")
    if args.portable:
        require(
            movie.stat().st_size <= 48 * 1024**2,
            "单文件预览超过 48 MiB，请缩短区间或交付目录",
        )
        encoded = base64.b64encode(movie.read_bytes()).decode()
        (out / "preview.html").write_text(
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            "<title>审片 "
            + args.base
            + '</title><body style="margin:0;background:#142220">'
            '<video controls playsinline style="width:100%;height:100vh" src="data:video/mp4;base64,'
            + encoded
            + '"></video></body></html>',
            encoding="utf8",
        )
    if args.editable:
        from .shot_pack import bundle

        report["editable_bytes"] = bundle(out, doc, files, first, last, excerpt)
    require(history == versions(root), "渲染期间有新版本，请复核")
    load(history[-1])
    report["outputs"] = {
        p.relative_to(out).as_posix(): digest(p) for p in out.rglob("*") if p.is_file()
    }
    write(out / "checks.json", report)
    print(movie)
