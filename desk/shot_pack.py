"""Small editable excerpts. Do not package source maps, feedback, previous edits or extra handles."""

import shutil
import subprocess

from .review_io import require, write
from .shot_render import ff, source


def encode(file, dest, windows, fps, *, voice=False):
    # Use the same frame clock as the composition. Do not stream-copy earlier GOPs.
    inputs = []
    chain = []
    labels = []
    for i, (start, end) in enumerate(windows):
        offset = max(0, start // fps - 1)
        inputs.extend(["-ss", str(offset), *source(file)])
        chain.append(
            f"[{i}:v:0]fps={fps},trim=start_frame={start - offset * fps}:end_frame={end - offset * fps},"
            f"setpts=PTS-STARTPTS[v{i}]"
        )
        labels.append(f"[v{i}]")
    chain.append("".join(labels) + f"concat=n={len(labels)}:v=1:a=0[out]")
    options = []
    if voice:
        start, end = windows[0]
        origin = start / fps - max(0, start // fps - 1)
        options = [
            "-map",
            "0:a:0",
            "-af",
            f"atrim=start={origin}:duration={(end - start) / fps},asetpts=PTS-STARTPTS",
            "-c:a",
            "aac",
            "-aac_coder",
            "fast",
            "-b:a",
            "160k",
        ]
    subprocess.run(
        ff(
            *inputs,
            "-filter_complex",
            ";".join(chain),
            "-map",
            "[out]",
            *options,
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-c:v",
            "libx264",
            "-crf",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "veryfast",
            dest,
        ),
        check=True,
    )


def selection(doc, first, last, mute):
    """Normalize reviewed actions to excerpt seconds. Do not reattach the wrong original word IDs."""
    cfg = doc["layout"]
    fps = cfg["fps"]
    start, end = first / fps, last / fps
    selected = []
    windows = []
    still = False
    for row in doc["actions"]:
        if row["end"] <= start or row["start"] >= end:
            continue
        require(
            row["start"] >= start - 1e-6 and row["end"] <= end + 1e-6,
            "可编辑摘录须完整包含动作，局部试看请去掉 --editable",
        )
        item = dict(row)
        for key in ["start", "hit", "end"]:
            item[key] = max(0, row[key] - start)
        if mute:
            item["sound"] = False
        if "clip" in row:
            if row["clip"] == "still":
                still = True
            else:
                a, h, b = row["clip"]
                x, y = round(a * fps), round(b * fps)
                require(
                    x < h * fps < y
                    and abs(a * fps - x) < 0.0001
                    and abs(b * fps - y) < 0.0001,
                    "可编辑摘录的录屏边界须落在输出帧上",
                )
                shift = sum(j - i for i, j in windows) - x
                item["clip"] = [n + shift / fps for n in (a, h, b)]
                windows.append((x, y))
        selected.append(item)
    return selected, windows, still


def bundle(out, doc, files, first, last, selection):
    cfg = doc["layout"]
    fps = cfg["fps"]
    start, end = first / fps, last / fps
    selected, windows, still = selection
    folder = out / "editable"
    folder.mkdir(mode=0o700)
    plan = {
        k: cfg[k]
        for k in ("size", "fit", "fps", "focus", "pip", "subtitle", "caption_pos")
    }
    plan.update(
        title="Excerpt",
        project="excerpt-" + doc["version"] + f"-{first}-{last}",
        actions=selected,
        media="master.mp4",
    )
    if cfg["cover"] is not None and start <= cfg["cover"] < end:
        plan["cover"] = cfg["cover"] - start
    encode(
        files["media"],
        folder / "master.mp4",
        [(first, last)],
        fps,
        voice=doc["clock"]["sound"],
    )
    if (out / "zh.srt").is_file():
        plan["srt"] = "zh.srt"
        shutil.copyfile(out / "zh.srt", folder / "zh.srt")
    if still:
        from PIL import Image

        plan["insert"] = "insert.png"
        with Image.open(files["insert"]) as im:
            frame = im.convert("RGBA")
            frame.info.clear()
            frame.save(folder / plan["insert"])
    if windows:
        plan["insert"] = "insert.mp4"
        encode(files["insert"], folder / plan["insert"], windows, fps)
    write(folder / "plan.json", plan)
    return sum(p.stat().st_size for p in folder.iterdir())
