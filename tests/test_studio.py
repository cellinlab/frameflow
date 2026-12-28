import tempfile
import unittest
from pathlib import Path

import frameflow as f
import studio as s


class Studio(unittest.TestCase):
    def setUp(self):
        self.p = f.read(f.ROOT / "examples/demo.json")
        self.p["source_sha256"] = "fixture"
        self.platforms = f.read(f.DEFAULT)

    def timeline(self):
        return f.timeline(self.p, *f.compile_plan(self.p, 6, self.platforms))

    def test_protected_thought(self):
        self.p["protect"] = [[0, 3, "one argument"]]
        with self.assertRaisesRegex(ValueError, "Protected"):
            self.timeline()
        self.p["protect"] = [[3, 4, "both"]]
        self.timeline()

    def test_rates(self):
        for invalid in ([1], [1, True], [1, 2.1], [1, float("nan")], [1, 0]):
            self.p["rates"] = invalid
            with self.assertRaises(ValueError):
                self.timeline()
        self.p["rates"] = [1, 1.25]
        t = self.timeline()
        self.assertAlmostEqual(t["duration"], 4.7)
        self.assertEqual(dict(t["clock"])[5], 2.7)
        self.assertEqual(s.chapters(t, [[5, "cue"]]), [[2.7, "cue"]])
        for bad in ([[2, "omitted"]], [[4, "ok"], [3, "order"]], [[True, "bool"]]):
            with self.assertRaises(ValueError):
                s.chapters(t, bad)

    def test_revision_and_pressure(self):
        t = self.timeline()
        self.p["rates"] = [1, 1.5]
        pairs = s.compare_rows(t, self.timeline())
        self.assertTrue(pairs[1]["pressure"])
        for key in ("source", "words_sha256"):
            with self.assertRaises(ValueError):
                s.compare_rows(t, {**t, key:"other"})

    def test_inspect(self):
        self.p["captions"][0][2] = "一条横拍。"
        report = s.inspect_plan(self.p, 6, self.platforms)
        self.assertEqual(report["listen"][0]["omitted"], [2])
        self.assertEqual(report["correction_candidates"][0][-2:], ["一条横拍","一条横拍。"])
        self.assertEqual(self.p["words"][0][0], "一条")

    def test_same_span_tokens(self):
        raw = [["横", 0, 1], ["拍", 0, 1], ["录", .5, 1.5]]
        self.assertEqual(f.join_shared(raw)[0], ["横拍", 0, 1])
        self.assertEqual(raw[0][0], "横")
        with self.assertRaises(ValueError):
            f.validate_words(f.join_shared(raw), 2)

    def test_fit(self):
        fit = dict(version=1, aspect=16/9, anchor=0.51)
        self.assertEqual(f.fit_anchor(fit, 16/9), 0.51)
        for key, val in [("version", 0), ("aspect", 1), ("anchor", -1), ("anchor", False)]:
            with self.assertRaises(ValueError):
                f.fit_anchor({**fit,key:val}, 16/9)

    def test_export_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"demo"
            s.demo(root)
            from desk.workbench import load, versions
            history = versions(root / "desk")
            self.assertEqual(len(history), 2)
            for folder in history:
                snap = load(folder)
                self.assertEqual(snap["clock"]["source"], f.digest(root/"test.mp4"))
            self.assertAlmostEqual(snap["actions"][0]["start"], 1.5)
            self.assertEqual(snap["clock"]["spans"][-1], [1.5, 4.7, 2.0, 6])
            self.assertNotIn(str(root), (root / "desk/index.html").read_text())
            rows = f.read(root/"compare/rows.json")
            self.assertEqual(rows[1]["times"], [1.5, None])
            self.assertEqual(rows[2]["times"], [2, 1.5])
            self.assertEqual(rows[3]["times"], [3.5, 2.7])
            self.assertAlmostEqual(f.probe(root/"edit/bili.mp4"), 4.7, delta=.034)
            self.assertEqual(len(f.read(root/"frames/frames.json")), 9)
            self.assertNotIn("/*DATA*/", (root/"compare/index.html").read_text())
            self.assertEqual(s.audio_id(root/"podcast/listen.m4a"), s.audio_id(root/"edit/bili.mp4"))
            posts = f.read(root/"edit/posts.json")
            posts[0]["copy"] += "!"
            (root/"edit/posts.json").unlink()
            f.write(root/"edit/posts.json", posts)
            s.audit(root/"edit", root/"delta.json", root/"after.json")
            changed = f.read(root/"delta.json")["changed"]
            self.assertEqual([k for k,v in changed.items() if v], [posts[0]["id"]])
            self.assertEqual(changed[posts[0]["id"]], ["post"])
            with self.assertRaises(FileExistsError):
                s.demo(root)

    def test_no_cumulative_rounding_drift(self):
        import os
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            camera = path / "ramp.mp4"
            f.ff("-f", "lavfi", "-i",
                 "nullsrc=s=128x72:r=30:d=24,geq=lum='16+floor(N/30)*9':cb=128:cr=128",
                 "-f", "lavfi", "-i", "anullsrc=r=48000:d=24",
                 "-c:v", "libx264", "-c:a", "aac", camera)
            for rate in (1, 1.25):
                spans = [[i + .015, i + .531, i * .516 / rate] for i in range(24)]
                dst = path / str(rate)
                dst.mkdir()
                before = Path.cwd()
                try:
                    os.chdir(dst)
                    f.cut(camera, spans, [rate]*24)
                finally:
                    os.chdir(before)
                master = dst / "master.mp4"
                f.check_streams(master, 24 * .516 / rate)
                with self.assertRaises(ValueError):
                    f.check_streams(master, 24 * .516 / rate + .38)
                levels = subprocess.check_output([
                    "ffmpeg", "-v", "error", "-i", master, "-vf", "scale=1:1",
                    "-pix_fmt", "gray", "-f", "rawvideo", "-"
                ])
                jumps = [i for i in range(1,len(levels)) if levels[i]-levels[i-1]>4]
                self.assertEqual(jumps, [round(x[2]*30) for x in spans[1:]])
