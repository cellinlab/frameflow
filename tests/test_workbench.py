"""Independent masters, edits, stale documents and a decoded window."""

import argparse
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from desk.review_clock import anchors, locate, translate, validate
from desk.review_io import digest, read
from desk.shot_motion import clip_time, compile_shots, pose
from desk.shot_render import compose, sounds
from desk.workbench import apply_locks, bench, load, versions


class TimeMap(unittest.TestCase):
    def setUp(self):
        self.a = dict(
            spans=[[0, 10, 0, 10]], cues=[dict(at=4, end=6, zh="一个例子", ids=[5, 6])]
        )
        self.b = dict(
            spans=[[0, 2, 0, 2], [2, 5, 4, 10]],
            cues=[dict(at=2, end=3, zh="一个例子", ids=[5, 6])],
        )

    def test_deleted_or_partial(self):
        for x, y, status in [(2, None, "已删"), (1, 6, "部分缺失"), (4, None, "保留")]:
            note = dict(kind="comment", **anchors(self.a, x, y))
            self.assertEqual(locate(note, self.b)["status"], status)
        self.assertEqual(translate(self.b["spans"], 2), ([[4, None]], True))
        self.assertEqual(
            translate(self.b["spans"], 5, reverse=True), ([[2.5, None]], True)
        )
        self.assertEqual(translate(self.b["spans"], 1, 4)[0], [[1.0, 2.0], [4.0, 8.0]])

    def test_no_nearest_word(self):
        n = dict(kind="keep", **anchors(self.a, 4, 5))
        self.assertEqual(locate(n, self.b)["status"], "保留")
        self.b["cues"][0]["ids"] = [15, 16]
        with self.assertRaises(ValueError):
            locate(n, self.b)
        with self.assertRaises(ValueError):
            locate(dict(kind="keep", **anchors(self.a, 2, 3)), self.b)

    def test_equal_total_but_rate_changed(self):
        other = dict(spans=[[0, 3, 0, 5], [3, 10, 5, 10]], cues=self.a["cues"])
        note = dict(kind="pace", at=0, end=10, **anchors(self.a, 0, 10))
        with self.assertRaisesRegex(ValueError, "节奏"):
            locate(note, other)

    def test_invalid_continuity(self):
        for rows in [
            [[0, 5, 0, 5], [6, 10, 6, 10]],
            [[0, 5, 5, 10], [5, 10, 0, 5]],
            [[0, 10, 10, 10]],
            [],
        ]:
            with self.assertRaises(ValueError):
                validate(rows, 10)

    def test_projection_and_control_points(self):
        plan = dict(
            actions=[
                dict(
                    id="a",
                    kind="click",
                    start=0,
                    hit={"word": 6},
                    end={"cue": 1, "edge": "end"},
                    zoom=1.3,
                    target=[0.65, 0.55],
                    bend=0.08,
                )
            ]
        )
        clock = dict(self.b, video=True, width=1280, height=720, seconds=5)
        s = compile_shots(plan, clock, {})["actions"][0]
        self.assertEqual(s["hit"], 2)
        self.assertEqual(pose(s, 2), (1.3, 0.65, 0.55))
        s["clip"] = [1, 1.5, 2.75]
        self.assertEqual(clip_time(s, 2), 1.5)
        self.assertAlmostEqual(clip_time(s, 2.5), 2.125)
        plan["actions"][0]["hit"] = {"source": 2.4}
        with self.assertRaisesRegex(ValueError, "删除"):
            compile_shots(plan, clock, {})

    def test_missing_id(self):
        with self.assertRaisesRegex(ValueError, "手调"):
            apply_locks({"actions": []}, {"open": {"target": [0, 1]}})

    def test_audio_window_exact(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a = dict(id="pick", kind="click", sound=True, hit=0.497)
            sounds([a], 0, 1, root / "all.wav")
            taps = sounds([a], 0.5, 0.75, root / "region.wav")
            self.assertAlmostEqual(taps[0]["at"], -0.003)
            with (
                wave.open(str(root / "region.wav")) as r,
                wave.open(str(root / "all.wav")) as full,
            ):
                full.setpos(24000)
                self.assertEqual(r.readframes(12000), full.readframes(12000))
            self.assertFalse(sounds([dict(a, sound=False)], 0, 1, root / "silent.wav"))


@unittest.skipUnless(
    shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required"
)
class Movie(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = p = Path(tmp.name)
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=320x180:rate=24:duration=2",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=d=2:r=48000",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                p / "test.mp4",
            ],
            check=True,
        )
        self.plan = dict(
            title="修改 </script> &",
            project="case",
            media="test.mp4",
            fps=24,
            cues=[dict(at=0.2, end=1, zh="示例", ids=[2, 3])],
            actions=[
                dict(id="run", kind="click", start=0.25, hit=0.5, end=1.1, sound=True)
            ],
        )
        self.out = p / "desk"
        self.f = p / "plan.json"

    def run_bench(self, *opts, plan=False):
        self.f.write_text(json.dumps(self.plan))
        command = [str(self.f)] if plan else []
        with redirect_stdout(io.StringIO()):
            bench(
                argparse.ArgumentParser(),
                [*command, "--out", str(self.out), *map(str, opts)],
            )
        return versions(self.out)[-1].name

    def test_window_decodes_the_same_moving_frames_as_the_full_master(self):
        from desk.review_clock import media_info
        from desk.shot_render import frames

        path = self.p / "test.mp4"
        meta = media_info(path)
        for fps in (24, 30):
            with frames(path, meta, 0, fps, (320, 180)) as frame:
                full = [frame(i).tobytes() for i in range(fps * 2)]
            for start in (fps // 2, fps * 3 // 2):
                with self.subTest(fps=fps, start=start):
                    with frames(path, meta, start, fps, (320, 180)) as frame:
                        clip = [
                            frame(i).tobytes() for i in range(start, start + fps // 2)
                        ]
                    self.assertGreater(len(set(clip)), 1)
                    self.assertTrue(all(a == b for a, b in zip(clip, full[start:])))

    def test_immutable_restore_and_manual(self):
        first = self.run_bench(plan=True)
        self.assertNotIn("修改 </script>", (self.out / "index.html").read_text())
        self.assertEqual(first, self.run_bench("--base", first, plan=True))
        self.assertEqual(len(versions(self.out)), 1)
        change = self.p / "manual.json"
        change.write_text(
            json.dumps(
                dict(
                    base=first, locks={"run": {"zoom": 2}, "captions": {"2,3": "核对"}}
                )
            )
        )
        second = self.run_bench("--base", first, "--manual", change)
        with self.assertRaisesRegex(ValueError, "旧版"):
            self.run_bench("--base", first)
        self.plan["actions"][0]["zoom"] = 1.55
        third = self.run_bench("--base", second, plan=True)
        d = load(self.out / third)
        self.assertEqual(d["actions"][0]["zoom"], 2)
        self.assertEqual(d["clock"]["cues"][0]["zh"], "核对")
        self.plan["cues"][0]["ids"] = [3, 4]
        with self.assertRaisesRegex(ValueError, "原词组"):
            self.run_bench("--base", third, plan=True)
        restored = self.run_bench("--base", third, "--restore", first)
        self.assertNotEqual(first, restored)
        self.assertEqual(
            load(self.out / restored)["actions"], load(self.out / first)["actions"]
        )
        self.assertEqual(len(versions(self.out)), 4)
        (self.p / "test.mp4").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "素材已变"):
            self.run_bench("--base", restored)

    def test_one_file_and_no_untracked_overwrite(self):
        first = self.run_bench(self.p / "test.mp4")
        self.assertEqual(load(self.out / first)["plan"]["title"], "test")
        html = (self.out / first / "index.html").read_text()
        self.assertIn('<meta name="frameflow-snapshot">', html)
        self.assertNotIn(
            '<meta name="frameflow-snapshot">', (self.out / "index.html").read_text()
        )
        with self.assertRaises(ValueError):
            self.run_bench(self.p / "test.mp4", "--base", "stale")

    def test_feedback_and_export(self):
        first = self.run_bench(plan=True)
        row = dict(
            at=0.5,
            end=None,
            box=[0.1, 0.2, 0.3, 0.4],
            text="再停一下",
            kind="comment",
            sha=digest(self.p / "test.mp4"),
        )
        f = self.p / "edits.json"
        for key in ["wrong", first]:
            f.write_text(
                json.dumps(dict(format="frameflow.notes/v1", version=key, rows=[row]))
            )
            if key == "wrong":
                with self.assertRaises(ValueError):
                    self.run_bench("--base", first, "--notes", f)
        second = self.run_bench("--base", first, "--notes", f)
        self.assertEqual(len(list((self.out / second).glob("*.jpg"))), 2)
        dest = self.p / "partial"
        with redirect_stdout(io.StringIO()):
            compose(
                argparse.ArgumentParser(),
                [
                    str(self.out),
                    "--base",
                    second,
                    "--range",
                    ".25",
                    "1.25",
                    "--portable",
                    "--editable",
                    "--out",
                    str(dest),
                ],
            )
        self.assertEqual(read(dest / "checks.json")["frames"], [6, 30])
        packed = dest / "editable"
        moved = self.p / "new-place"
        packed.rename(moved)
        raw = (moved / "plan.json").read_text()
        self.assertNotIn("再停一下", raw)
        self.assertNotIn(str(self.p), raw)
        reopened = self.p / "new-desk"
        with redirect_stdout(io.StringIO()):
            bench(
                argparse.ArgumentParser(),
                [str(moved / "plan.json"), "--out", str(reopened)],
            )
        view = load(versions(reopened)[0])
        self.assertEqual(view["actions"][0]["hit"], 0.25)
        self.assertEqual(view["notes"], [])
        self.assertAlmostEqual(view["clock"]["seconds"], 1, places=3)
        self.assertTrue((dest / "preview.html").is_file())
        self.assertNotIn("再停一下", (dest / "preview.html").read_text())
        with self.assertRaises(ValueError):
            compose(
                argparse.ArgumentParser(),
                [str(self.out), "--base", first, "--out", str(dest)],
            )


if __name__ == "__main__":
    unittest.main()
