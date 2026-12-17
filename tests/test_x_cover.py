import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import frameflow as f


def sample(path, count):
    return subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path, "-frames:v", str(count),
        "-vf", "scale=64:36:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"
    ])


class Opening(unittest.TestCase):
    def test_custom_poster_and_return_to_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            cover, out = Path(tmp) / "custom.jpg", Path(tmp) / "out"
            f.ff("-f", "lavfi", "-i", "color=green:s=640x360", "-frames:v", 1, cover)
            subprocess.check_output([sys.executable, f.ROOT / "frameflow.py", "demo", out, "--x-cover", cover])
            self.assertEqual(cover.read_bytes(), (out / "x.jpg").read_bytes())
            x, other = out / "x.mp4", out / "yt.mp4"
            ref = sample(cover, 1)
            frames = sample(x, 2)
            size = len(ref)
            self.assertEqual(len(frames), size * 2)

            def error(a, b):
                return sum(abs(i - j) for i, j in zip(a, b)) / size

            self.assertLess(error(frames[:size], ref), 10)
            self.assertGreater(error(frames[size:], ref), 40)
            self.assertLess(error(frames[size:], sample(other, 2)[size:]), 10)
            for args in [
                ("ffprobe", "-v", "error", "-show_entries", "stream=nb_frames,duration", "-of", "csv"),
                ("ffmpeg", "-v", "error", "-i"),
            ]:
                extra = [] if args[0] == "ffprobe" else ["-map", "0:a", "-c", "copy", "-f", "hash", "-"]
                self.assertEqual(f.run(*args, x, *extra), f.run(*args, other, *extra))
