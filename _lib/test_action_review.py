"""An actual one-frame flash must land on the planned contact tile."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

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
