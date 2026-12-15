from pathlib import Path
import subprocess
import tempfile
import unittest
import frameflow as f


class Edits(unittest.TestCase):
    def setUp(self):
        self.plan = f.read(f.ROOT / "examples/demo.json")
        self.platforms = f.read(f.DEFAULT)

    def compile(self):
        return f.compile_plan(self.plan, 6, self.platforms)

    def test_cut_and_caption_map(self):
        spans, rows, total = self.compile()
        self.assertEqual(spans, [[0, 1.5, 0], [2, 6, 1.5]])
        self.assertEqual(total, 5.5)
        self.assertEqual(rows[1][:2], [1.5, 3])

    def test_reject_bad_ranges(self):
        for keep in [[], [[0, 1], [1, 6]], [[3, 5], [0, 1]], [[0, 9]], [[1.2, 3]]]:
            self.plan["keep"] = keep
            with self.assertRaises(ValueError):
                self.compile()

    def test_omitted_caption(self):
        self.plan["captions"].pop()
        with self.assertRaises(ValueError):
            self.compile()

    def test_deleted_word(self):
        self.plan["captions"][0][1] = 2
        with self.assertRaises(ValueError):
            self.compile()

    def test_language_policy(self):
        self.plan["captions"][1][3] = ""
        with self.assertRaises(ValueError):
            self.compile()
        for value in self.platforms.values():
            value[2] = "zh"
        self.compile()

    def test_time_units(self):
        raw = {
            "result": {
                "utterances": [
                    {"words": [dict(text="AI", start_time=100, end_time=350)]}
                ]
            }
        }
        alt = {"segments": [{"words": [dict(word="AI", start=0.1, end=0.35)]}]}
        self.assertEqual(f.words(raw), [["AI", 0.1, 0.35]])
        self.assertEqual(f.words(alt), f.words(raw))

    def test_bad_timing(self):
        for ws in [[], [["a", 0, 0]], [["b", 0, 2]], [["a", 0, 0.2], ["b", 0.1, 0.8]]]:
            with self.assertRaises(ValueError):
                f.validate_words(ws, 1)

    def test_ass_text(self):
        self.assertEqual(f.clean(r"{\b1}Title" + "\nline"), "｛／b1｝Title line")

    def test_cover_end(self):
        self.plan["cover_times"] = {"x": 5.5}
        with self.assertRaises(ValueError):
            self.compile()

    def test_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            dst = Path(folder) / "plan.json"
            f.write(dst, {"old": 1})
            with self.assertRaises(FileExistsError):
                f.write(dst, {"old": 2})
            self.assertEqual(f.read(dst), {"old": 1})

    def test_six_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "review"
            subprocess.run(
                [f.sys.executable, str(f.ROOT / "frameflow.py"), "demo", str(out)],
                check=True,
            )
            self.assertEqual(len(list(out.glob("*.mp4"))), 6)
            hashes = set()
            for key, (_, layout, lang) in self.platforms.items():
                src = str(out / (key + ".mp4"))
                self.assertAlmostEqual(f.probe(src), 5.5, delta=0.06)
                size = f.run(
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v",
                    "-show_entries",
                    "stream=width,height",
                    "-of",
                    "csv=p=0",
                    src,
                ).strip()
                self.assertEqual(size, "360,640" if layout == "portrait" else "640,360")
                hashes.add(
                    f.run(
                        "ffmpeg",
                        "-v",
                        "error",
                        "-i",
                        src,
                        "-map",
                        "0:a",
                        "-c",
                        "copy",
                        "-f",
                        "hash",
                        "-hash",
                        "sha256",
                        "-",
                    )
                )
                self.assertTrue((out / (key + ".jpg")).stat().st_size)
                self.assertEqual(
                    "One landscape take" in (out / (key + ".ass")).read_text(),
                    lang == "zh+en",
                )
            self.assertEqual(len(hashes), 1)
            self.assertNotIn("/*ITEMS*/", (out / "index.html").read_text())
