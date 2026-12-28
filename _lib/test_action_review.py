"""An actual one-frame flash must land on the planned contact tile."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import shotlist_gate
import visual_review


@unittest.skipUnless(shutil.which(visual_review._ffmpeg_bin()), "FFmpeg required")
class ActionReviewTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="点铃 ")))
        self.plan = shotlist_gate.HERE.parent / "reference/MultiShot_VideoAgent/shotlist_example.json"
        self.movie = self.root / "test.mp4"

    def make_video(self, fps, frames):
        subprocess.run(
            [
                visual_review._ffmpeg_bin(),
                "-nostdin",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=black:s=90x160:r={fps},drawbox=0:0:iw:ih:white:fill:enable='eq(n,108)'",
                "-frames:v",
                str(frames),
                "-threads",
                "1",
                self.movie,
            ],
            check=True,
        )

    def test_review_requires_every_frame_and_never_relabels_old_sheet(self):
        self.make_video(24, 25)
        report = visual_review.run_visual_review(self.movie, self.root, n_frames=5)
        self.assertEqual([f["time_s"] for f in report["frames"]], [0, .25, .5, .75, 1])
        sheet = Path(report["sheet"])
        self.assertEqual(report["sheet_sha256"], visual_review.digest(sheet))
        old = {p: p.read_bytes() for p in
               [sheet, self.root/"visual_review.json", self.root/"visual_review.md"]}
        self.make_video(24, 26)
        self.assertNotEqual(report["video_sha256"], visual_review.digest(self.movie))
        for frames in ([], [(0, Image.new("RGB", (10, 10)))]):
            with (patch.object(visual_review, "_extract_frames", return_value=frames),
                  self.assertRaisesRegex(ValueError, "missing review frames")):
                visual_review.run_visual_review(self.movie, self.root, n_frames=5)
            self.assertEqual({p: p.read_bytes() for p in old}, old)

        with (patch.object(visual_review, "_review_text", side_effect=ValueError("notes")),
              self.assertRaisesRegex(ValueError, "notes")):
            visual_review.run_visual_review(self.movie, self.root, n_frames=5)
        self.assertEqual({p: p.read_bytes() for p in old}, old)
        for count in (0, -1, 27):
            with self.assertRaises(ValueError):
                visual_review.run_visual_review(self.movie, self.root/"new", n_frames=count)
            self.assertFalse((self.root/"new/qa_16frames.jpg").exists())

    def test_same_review_clock_for_dialogue_and_subtitles(self):
        root = shotlist_gate.HERE.parent
        for path, t in [("017-vox-v4/src/timeline.json", 5),
                        ("b-vibe/b006-on-the-way/timeline_plan_v2.json", 17)]:
            self.assertTrue(visual_review._cue_at(visual_review._load_cues(root / path), t))
        rows = [dict(t0=0, t1=1, text="前"), dict(t0=1, t1=2, text="后"),
                dict(t0=.5, t1=2, text="同时")]
        self.assertEqual(visual_review._cue_at(rows, 1), "后 / 同时")

    def test_single_flash_and_geometry(self):
        self.make_video(24, 324)
        report = visual_review.run_action_review(self.movie, self.root, self.plan)
        self.assertEqual(report["sampled_frames"], [78, 108, 110, 164, 186, 211, 212, 288])
        self.assertTrue(report["needs_visual_review"])
        with Image.open(self.root / report["shots"][0]["sheet"]) as sheet:
            self.assertEqual(sheet.size, (1080, 504))
            self.assertEqual(
                [sheet.getpixel((135 + 270 * i, 240))[0] > 235 for i in range(4)],
                [False, True, False, False],
            )

    def test_wrong_fps_and_short_clips(self):
        for fps, frames, reason in [(30, 324, "presentation time"), (24, 80, "missing planned frames")]:
            self.make_video(fps, frames)
            with self.assertRaisesRegex(ValueError, reason):
                visual_review.run_action_review(self.movie, self.root, self.plan)
            self.assertFalse((self.root / "action_review.json").exists())

    def test_context_and_small_missing_prop(self):
        preview = self.root / "compressed.mp4"
        for path, show in [(self.movie, 108), (preview, -1)]:
            subprocess.run([
                visual_review._ffmpeg_bin(), "-v", "error", "-f", "lavfi", "-i",
                f"color=black:s=180x320:r=24,drawbox=72:136:8:8:white:fill:enable='eq(n,{show})'",
                "-frames:v", "324", "-threads", "1", path,
            ], check=True)
        report = visual_review.run_action_review(self.movie, self.root, self.plan, context=3, preview=preview)
        self.assertEqual([w["center"] for w in report["windows"]], [108, 180, 211])
        cut = report["windows"][1]["samples"]
        self.assertEqual([r["frame"] for r in cut], list(range(177, 183)))
        self.assertEqual([r["shot_id"] for r in cut], ["S02"]*3 + ["S03"]*3)
        peak = report["comparison"]["differences"][0]
        self.assertEqual(peak["frame"], 108)
        self.assertLess(peak["global_rmse"], 10)
        self.assertGreater(peak["patch_rmse"], 150)
        self.assertEqual(peak["size"], [360, 640])
        self.assertTrue((self.root / "details.png").is_file())
        before = (self.root / "action_review.json").read_bytes()
        self.make_video(30, 324)
        with self.assertRaisesRegex(ValueError, "presentation time"):
            visual_review.run_action_review(preview, self.root, self.plan, context=3, preview=self.movie)
        self.assertEqual(before, (self.root / "action_review.json").read_bytes())
