"""Deterministic layout checks. Detection accuracy needs real video."""
import unittest
import shutil
import subprocess
import tempfile
from pathlib import Path

from scripts.portrait_layout import apply, detect, gate, layout, windows


class PortraitTests(unittest.TestCase):
    def test_touching_and_overlapping(self):
        plan = dict(duration=10, center=[[1, 5], [7, 8]], cards=[dict(a=3, b=7)])
        self.assertEqual(windows(plan), [[1, 8]])
        self.assertEqual(plan["center"][0], [1, 5])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools required")
    def test_background_loop_and_return_to_crop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def run(*args):
                return subprocess.check_output(["ffmpeg", "-v", "error", *args])
            portrait, wide, out = (root / name for name in ("p.mp4", "w.mp4", "out.mp4"))
            for name, shape, color, length in [
                (portrait, "1080x1920", "red", 1),
                (wide, "320x180", "blue", 1),
                (root / "portrait-background.mp4", "90x160", "green", 0.2),
            ]:
                run("-f", "lavfi", "-i", f"color={color}:s={shape}:r=30:d={length}",
                    "-f", "lavfi", "-i", "anullsrc", "-shortest", "-c:v", "libx264",
                    "-preset", "ultrafast", "-c:a", "aac", name)
            plan = dict(duration=1, cards=[], center=[[0.1, 0.9]])
            apply(plan, portrait, wide, out, root)
            def pixel(t, y):
                return run("-ss", t, "-i", out, "-vf", f"crop=8:8:540:{y},scale=1:1",
                           "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
            self.assertGreater(pixel("0.5", 64)[1], 90)
            self.assertGreater(pixel("0.5", 960)[2], 200)
            self.assertGreater(pixel("0.93", 960)[0], 200)
            def audio(path):
                return run("-i", path, "-map", "0:a", "-c", "copy", "-f", "hash", "-")
            self.assertEqual(audio(portrait), audio(out))

    def test_short_lean(self):
        self.assertEqual(detect([.55, .73, .74, .75, .58]), [])

    def test_recover_and_trigger_again(self):
        series = [.55] + [.7] * 4 + [.63, .60, None, .61, .61, .61] + [.8] * 4
        self.assertEqual(detect(series), [[.25, 2.75], [2.75, 3.75]])

    def test_no_detection(self):
        self.assertEqual(detect([None] * 20), [])
        self.assertEqual(detect([.8] * 4 + [None] * 12), [[0, 3]])

    def test_parameters(self):
        self.assertEqual(detect([.72] * 5, .75, .65), [])
        with self.assertRaises(ValueError):
            detect([], .6, .7)
        with self.assertRaises(ValueError):
            gate(8, 9, 8.99)

    def test_full_card_and_caption_separation(self):
        for w, h in [(960, 960), (900, 1200), (1600, 900), (1200, 540)]:
            d = layout(w, h)
            self.assertGreaterEqual(d['top'], 0)
            self.assertGreaterEqual(d['y'], d['top'] + 608 + 32)
            self.assertLessEqual(d['y'] + d['h'], 1920)
            self.assertEqual(d['x'] * 2 + d['w'], 1080)
            self.assertAlmostEqual(d['w'] / d['h'], w / h, delta=.008)


if __name__ == "__main__":
    unittest.main()
