"""Resolve speech and visual events onto an existing, locked movie."""

import re

from .review_clock import media_info, translate
from .review_io import number, require


def point(xy):
    require(
        isinstance(xy, list)
        and len(xy) == 2
        and all(number(x) and 0 <= x <= 1 for x in xy),
        "位置须为画幅内归一化坐标",
    )
    return xy


def duration(t):
    require(number(t) and t >= 0, "时间应为非负秒数")
    return t


def moment(ref, clock):
    if not isinstance(ref, dict):
        return duration(ref)
    if "source" in ref:
        pieces, ok = translate(clock["spans"], duration(ref["source"]), reverse=True)
        require(ok, "动作原片落点已被删除，请重新指定")
        value = pieces[0][0]
    else:
        if "word" in ref:
            matches = [c for c in clock["cues"] if ref["word"] in c.get("ids", [])]
            require(len(matches) == 1, "没有匹配的原词所在语句")
            cue = matches[0]
        else:
            n = ref["cue"]
            require(type(n) is int and 1 <= n <= len(clock["cues"]), "字幕序号越界")
            cue = clock["cues"][n - 1]
        edge = ref.get("edge", "at")
        require(edge in ("at", "end"), "需指定语句起点或终点")
        value = cue[edge]
    shift = ref.get("offset", 0)
    require(number(shift), "偏移无效")
    return value + shift


def compile_shots(plan, clock, files):
    fps = plan.get("fps", 30)
    require(type(fps) is int and 1 <= fps <= 120, "输出帧率无效")
    w, h = clock["width"] or 1280, clock["height"] or 720
    scale = min(1, 1280 / max(w, h))
    size = plan.get("size", [max(128, round(n * scale / 2) * 2) for n in (w, h)])
    require(
        len(size) == 2
        and all(type(n) is int and n % 2 == 0 and 128 <= n <= 4096 for n in size),
        "画幅须为 128–4096 之间的偶数",
    )
    fit = plan.get("fit", "contain")
    require(fit in ("cover", "contain"), "未知画面适配")
    pip = plan.get("pip")
    if pip is not None:
        require(
            len(pip) == 4
            and all(number(v) and v >= 0 for v in pip)
            and min(pip[2:]) > 0.02
            and max(pip[0] + pip[2], pip[1] + pip[3]) <= 1,
            "小窗越界",
        )
    layout = dict(
        fps=fps,
        size=size,
        focus=point(plan.get("focus", [0.5, 0.5])),
        fit=fit,
        pip=pip,
        subtitle=plan.get("subtitle", False),
        caption_pos=point(plan.get("caption_pos", [0.5, 0.88])),
        cover=plan.get("cover"),
        sound=plan.get("sound", False),
    )
    require(
        type(layout["subtitle"]) is bool and type(layout["sound"]) is bool,
        "字幕与音效开关应为布尔值",
    )
    if layout["cover"] is not None:
        require(duration(layout["cover"]) < clock["seconds"], "封面时间越界")
    if "insert" in files:
        p = files["insert"]
        layout["still"] = p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
        if not layout["still"]:
            meta = media_info(p)
            require(meta["video"], "操作素材需要画面")
        else:
            from PIL import Image

            with Image.open(p) as im:
                im.verify()
    actions = []
    for row in plan.get("actions", []):
        ident = row["id"]
        require(
            clock["video"]
            and isinstance(ident, str)
            and ident != "layout"
            and re.fullmatch("[a-zA-Z0-9_-]{1,64}", ident),
            "需要画面及稳定的动作 ID",
        )
        kind = row.get("kind", "focus")
        require(
            kind in ("click", "type", "drag", "focus", "explain", "show"),
            "未知镜头类型",
        )
        a, b = (moment(row[k], clock) for k in ("start", "end"))
        h = moment(row["hit"], clock) if "hit" in row else a + (b - a) * 0.55
        require(
            0 <= a < h < b <= clock["seconds"] + 0.001
            and (not actions or a >= actions[-1]["end"])
            and round(a * fps) < round(h * fps) < round(b * fps),
            "动作时间越界、乱序、重叠或落点折叠",
        )
        zoom, bend = row.get("zoom", 1), row.get("bend", 0)
        require(
            number(zoom) and 1 <= zoom <= 4 and number(bend) and abs(bend) <= 0.5,
            "放大或曲线越界",
        )
        label = row.get("label", "")
        require(isinstance(label, str) and len(label) <= 120, "图解文字过长")
        sound = row.get("sound", layout["sound"])
        require(type(sound) is bool, "音效应为布尔值")
        shot = dict(
            id=ident,
            kind=kind,
            start=a,
            end=b,
            hit=h,
            zoom=zoom,
            bend=bend,
            label=label,
            sound=sound,
            origin=point(row.get("origin", [0.18, 0.72])),
            target=point(row.get("target", [0.5, 0.5])),
        )
        if "clip" in row:
            require("insert" in files, "缺少插入素材")
            clip = row["clip"]
            if layout["still"]:
                require(clip == "still", "静态插入用 still")
            else:
                require(
                    isinstance(clip, list)
                    and len(clip) == 3
                    and all(number(n) for n in clip)
                    and 0 <= clip[0] < clip[1] < clip[2] <= meta["seconds"] + 0.001,
                    "录屏须指定素材的起始、操作落点和结束秒数",
                )
            shot["clip"] = clip
        actions.append(shot)
    return dict(actions=actions, layout=layout)


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def pose(s, t):
    """World coordinates. Hold framing at the click; transform target and cursor together."""
    u = ease((t - s["start"]) / (s["hit"] - s["start"]))
    v = ease((t - s["hit"]) / (s["end"] - s["hit"]))
    x, y = s["origin"]
    tx, ty = s["target"]
    z = 1 + (s["zoom"] - 1) * min(1, u * 1.6, 2 * (1 - v))
    return z, x + (tx - x) * u, y + (ty - y) * u - 4 * s["bend"] * u * (1 - u)


def clip_time(s, t):
    a, h, b = s["clip"]
    if t < s["hit"]:
        return a + (h - a) * (t - s["start"]) / (s["hit"] - s["start"])
    return h + (b - h) * (t - s["hit"]) / (s["end"] - s["hit"])
