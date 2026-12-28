"""Data contract shared by the standalone framing tool and the editor."""

import unittest
from copy import deepcopy

from desk.review_clock import from_timeline, locate, validate
from desk.shot_pack import selection
from desk.workbench import imported


class Handoff(unittest.TestCase):
    def setUp(self):
        self.source = "a" * 64
        self.movie = "b" * 64
        self.cut = dict(
            source=self.source,
            outputs={"preview.mp4": self.movie},
            spans=[[0, 1.5, 0], [2, 6, 1.5]],
            rates=[1, 1.25],
            captions=[[0, 1.5, "横拍", "film"], [1.5, 4.7, "构图", "frame"]],
            ids=[[0, 1], [3, 4]],
        )
        self.sheet = {
            "format": "frameflow.notes/v1",
            "version": None,
            "rows": [
                dict(
                    sha=self.source,
                    at=2.5,
                    end=None,
                    box=[0.25, 0.2, 0.3, 0.2],
                    text="核对边缘",
                    kind="layout",
                )
            ],
        }
        self.master = dict(
            stamps=dict(media=self.source),
            clock=dict(seconds=6, video=True, spans=[[0, 6, 0, 6]], cues=[]),
        )

    def retime(self, row):
        spans, cues, source = from_timeline(
            self.cut, self.movie, dict(seconds=4.7, fps=30)
        )
        self.assertEqual(source, self.source)
        validate(spans, 4.7)
        note = imported(dict(self.sheet, rows=[row]), self.master, None)[0]
        return locate(note, dict(spans=spans, cues=cues))

    def test_same_source_after_cut_and_speed_change(self):
        row = self.sheet["rows"][0]
        self.assertAlmostEqual(self.retime(row)["mapped"][0][0], 1.9)
        self.assertEqual(self.retime(dict(row, at=1.7))["status"], "已删")
        self.assertEqual(self.retime(dict(row, at=1.25, end=2.5))["status"], "部分缺失")

    def test_require_explicit_release(self):
        row = self.sheet["rows"][0]
        for change in [dict(at=1.7, end=1.9, kind="keep"), dict(end=3.2, kind="pace")]:
            with self.assertRaises(ValueError):
                self.retime(dict(row, **change))
        self.assertEqual(self.retime(dict(row, end=3.2, kind="keep"))["status"], "保留")

    def test_cross_file_and_invalid_boxes(self):
        for patch in [
            dict(sha=self.movie),
            dict(box=[0, 0, 1.01, 1]),
            dict(at=6),
            dict(end=12),
            dict(kind="keep"),
            dict(kind="pace"),
            dict(text=""),
        ]:
            with self.assertRaises(ValueError):
                self.retime(dict(self.sheet["rows"][0], **patch))
        with self.assertRaises(ValueError):
            from_timeline(self.cut, self.source, dict(seconds=4.7, fps=30))

    def test_frame_rounding_does_not_create_source_time(self):
        for duration in (4.68, 4.7, 4.72):
            meta = dict(seconds=duration, fps=30)
            spans, cues, _ = from_timeline(self.cut, self.movie, meta)
            validate(spans, meta["seconds"])
            self.assertLessEqual(spans[-1][3], 6)
            self.assertLessEqual(cues[-1]["end"], duration)
        with self.assertRaises(ValueError):
            from_timeline(self.cut, self.movie, dict(seconds=5, fps=30))

    def test_excerpt_keeps_complete_actions_and_drops_context(self):
        doc = dict(
            layout=dict(fps=30),
            actions=[
                dict(id="cursor", start=1, hit=1.8, end=2.5, clip=[2, 3, 4], sound=True)
            ],
        )
        original = deepcopy(doc)
        with self.assertRaises(ValueError):
            selection(doc, 32, 75, False)
        selected, windows, still = selection(doc, 30, 75, True)
        self.assertEqual(selected[0]["clip"], [0, 1, 2])
        self.assertFalse(selected[0]["sound"])
        self.assertEqual(windows, [(60, 120)])
        self.assertFalse(still)
        self.assertEqual(doc, original)
