"""Monotonic piecewise time maps. Seconds on the master and on the original."""

import re
from fractions import Fraction

from .review_io import number, probe, read, require, subtitles

EPS = 0.00001


def media_info(path):
    info = probe(path)
    video = next(
        (
            s
            for s in info["streams"]
            if s["codec_type"] == "video"
            and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    audio = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    stream = video or audio
    require(stream, "缺少音视频轨")
    seconds = float(stream.get("duration", info["format"].get("duration", 0)))
    require(number(seconds) and seconds > 0, "无法确定媒体长度")
    return dict(
        seconds=seconds,
        sound=bool(audio),
        video=bool(video),
        width=stream.get("width"),
        height=stream.get("height"),
        fps=float(Fraction(video["avg_frame_rate"]))
        if video and video.get("avg_frame_rate") != "0/0"
        else None,
    )


def from_timeline(doc, media_sha, meta):
    """Read native FrameFlow edit intervals. Only absorb the final video frame rounding."""
    require(
        media_sha in doc.get("outputs", {}).values(),
        "视频与时间线不匹配，旧版导出请使用显式 map 或重新渲染",
    )
    cuts, rates = doc["spans"], doc["rates"]
    require(len(cuts) == len(rates) > 0, "剪口和变速未一一对应")
    spans = []
    for (a, b, at), rate in zip(cuts, rates):
        require(
            all(number(x) for x in (a, b, at, rate)) and 1 <= rate <= 2,
            "时间或速度无效",
        )
        spans.append([at, at + (b - a) / rate, a, b])
    duration = meta["seconds"]
    delta = duration - spans[-1][1]
    require(abs(delta) <= 1 / (meta["fps"] or 30) + 0.002, "导出与剪辑计划相差超过一帧")
    if delta < 0:
        spans[-1][1] = duration
        spans[-1][3] += delta * rates[-1]
    elif delta > EPS:
        # A repeated tail frame carries no additional source time. Do not invent any.
        duration = spans[-1][1]
        meta["seconds"] = duration
    require(len(doc["ids"]) == len(doc["captions"]), "字幕索引与时间线不匹配")
    cues = []
    for (a, b, zh, _), (i, j) in zip(doc["captions"], doc["ids"]):
        require(
            type(i) is int and type(j) is int and 0 <= i <= j < 1000000, "原词号无效"
        )
        cues.append(dict(at=a, end=min(b, duration), zh=zh, ids=list(range(i, j + 1))))
    return spans, cues, doc["source"]


def validate(spans, duration):
    stop = origin = 0
    require(isinstance(spans, list) and spans, "缺少时间映射")
    for row in spans:
        require(len(row) == 4 and all(number(n) for n in row), "时间映射须为四个秒数")
        a, b, c, d = row
        require(
            0 <= a < b and 0 <= c < d and abs(a - stop) < EPS and c >= origin - EPS,
            "时间映射有空洞、倒序或重叠",
        )
        stop, origin = b, d
    require(abs(duration - stop) <= 0.002, "时间映射未覆盖本版媒体")


def translate(spans, start, end=None, *, reverse=False):
    """Return covered subintervals only. Never bridge, snap or resurrect a missing range."""
    point = end is None
    pieces = []
    covered = 0
    for a, b, c, d in spans:
        if reverse:
            a, b, c, d = c, d, a, b
        if point:
            if a <= start < b:
                return [[c + (start - a) * (d - c) / (b - a), None]], True
            continue
        x, y = max(a, start), min(b, end)
        if y - x > EPS:
            covered += y - x
            pieces.append(
                [c + (x - a) * (d - c) / (b - a), c + (y - a) * (d - c) / (b - a)]
            )
    return pieces, bool(pieces) and not point and abs(covered - (end - start)) < EPS


def bind(spec, paths, stamps):
    meta = media_info(paths["media"])
    duration = meta["seconds"]
    if "timeline" in paths:
        require(
            not {"map", "cues", "source", "source_sha256", "srt"}.intersection(spec),
            "请只选一种时间依据",
        )
        spans, cues, source = from_timeline(
            read(paths["timeline"]), stamps["media"], meta
        )
        duration = meta["seconds"]
    else:
        spans = spec.get("map", [[0, duration, 0, duration]])
        if "map" in spec:
            require(
                "source" in paths or "source_sha256" in spec, "跨版映射需要原件指纹"
            )
        else:
            require(
                not {"source", "source_sha256"}.intersection(spec), "跨版需明确时间映射"
            )
        source = stamps.get("source", spec.get("source_sha256", stamps["media"]))
        if "source" in paths:
            require(
                "source_sha256" not in spec
                and spans[-1][3] <= media_info(paths["source"])["seconds"] + 0.002,
                "原片范围或标识不符",
            )
        cues = spec.get("cues", [])
        if "srt" in paths:
            require("cues" not in spec, "重复字幕来源")
            cues = [
                dict(at=a / 1000, end=b / 1000, zh=text)
                for a, b, text in subtitles(paths["srt"])
            ]
    require(
        isinstance(source, str) and re.fullmatch("[a-f0-9]{64}", source), "原片指纹无效"
    )
    validate(spans, duration)
    ids = set()
    previous = 0
    for c in cues:
        require(
            number(c["at"])
            and number(c["end"])
            and previous - EPS <= c["at"] < c["end"] <= duration + 0.002,
            "字幕时间越界",
        )
        previous = c["end"]
        require(isinstance(c["zh"], str) and c["zh"].strip(), "缺少字幕文字")
        for word in c.get("ids", []):
            require(type(word) in [str, int] and word not in ids, "原词标识重复或无效")
            ids.add(word)
    return dict(meta, source=source, spans=spans, cues=cues)


def anchors(clock, at, end):
    ranges, ok = translate(clock["spans"], at, end)
    require(ok, "批注越出时间映射")
    found = [
        c
        for c in clock["cues"]
        if c["end"] > at and (c["at"] <= at if end is None else c["at"] < end)
    ]
    speeds = []
    if end is not None:
        for x, y in ranges:
            hits, _ = translate(clock["spans"], x, y, reverse=True)
            speeds.append((hits[0][1] - hits[0][0]) / (y - x))
    return dict(
        ranges=ranges,
        speeds=speeds,
        ids=[i for c in found for i in c.get("ids", [])],
        quote=" ".join(c["zh"] for c in found),
    )


def locate(note, clock):
    pieces = []
    complete = True
    for i, (a, b) in enumerate(note["ranges"]):
        hits, full = translate(clock["spans"], a, b, reverse=True)
        if note["kind"] == "pace" and note.get("speeds"):
            for x, y in hits:
                src, _ = translate(clock["spans"], x, y)
                require(
                    abs(y - x - note["speeds"][i] * (src[0][1] - src[0][0])) < EPS,
                    "已锁定的节奏变化",
                )
        pieces.extend(hits)
        complete &= full
    status = "保留" if complete else "部分缺失" if pieces else "已删"
    if complete and note["ids"]:
        seen = {
            i
            for c in clock["cues"]
            for i in c.get("ids", [])
            if any(
                c["end"] > a and (c["at"] <= a if b is None else c["at"] < b)
                for a, b in pieces
            )
        }
        if not set(note["ids"]) <= seen:
            status = "词号变更"
    if note["kind"] in ("keep", "pace"):
        require(status == "保留", "保护段缺失或原词变化，请先复核原声或明确解除保护")
        if note["kind"] == "pace":
            require(
                abs(sum(b - a for a, b in pieces) - (note["end"] - note["at"])) < EPS,
                "已锁定的节奏变化",
            )
    return dict(note, mapped=pieces, status=status)
