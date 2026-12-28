"""One offline annotation control shared by existing players and versioned reviews."""

import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parent


def inline(payload):
    return json.dumps(
        payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", r"\u003c")


def annotate(html, *, files=None, version=None, timeline=None):
    """Never include absolute paths, audio/word evidence or earlier notes in review exports."""
    config = dict(files=files or {}, version=version, timeline=timeline)
    script = (ASSETS / "review-notes.js").read_text(encoding="utf8")
    i = html.rfind("</script>")
    if i < 0:
        raise ValueError("审片模板缺少播放器脚本")
    return (
        html[:i]
        + "\n;"
        + script
        + "\nattachNotes("
        + inline(config)
        + ");\n"
        + html[i:]
    )
