"""Tests with generated calibration clips and noise. No historical media needed."""

from contextlib import chdir
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from scipy.io import wavfile

from cuts import plan
import render_cut as render


def source(path, size="90x160", count=100, rate=24):
    subprocess.run(
        [
            render.FF,
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=color=navy:size={size}:rate={rate},drawbox=10:42:62:8:orange:fill",
            "-frames:v",
            str(count),
            "-threads",
            "1",
            "-y",
            path,
        ],
        check=True,
    )


class PictureTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory(prefix="出招 test "))))
        Path("raw").mkdir()

    def test_no_asset_reads_on_import_and_reusable_audio_clock(self):
        import drop

        self.assertFalse(Path("env.npy").exists())
        self.assertEqual(len(drop.envelope(np.zeros(97), 35, 135)), 2)
        import mix
        import rock
        import foley

        def impulse(*_):
            return np.r_[1.0, np.zeros(499)]

        for script, short in [(mix, False), (rock, True)]:
            cut = plan(short)
            with (
                patch.object(foley, "sample", impulse),
                patch.object(script, "unique"),
                patch.object(script, "read", return_value=np.zeros((48000 * 30, 2))),
            ):
                file = script.build(cut)
            rate, track = wavfile.read(file)
            self.assertEqual((rate, len(track)), (48000, 2000 * cut.frames))
            t = cut.anchors[0] * 2000
            self.assertGreater(abs(track[t]).max(), 0.5)
            self.assertLess(abs(track[t - 1]).max(), 0.05)

    def test_contact_is_not_painted_over(self):
        image = np.full((1920, 1080, 3), 12, np.uint8)
        for pos in ((0.23, 0.37), (0.9999, 0.9999), (0, 0)):
            x, y = render.point(image, pos)
            image[y, x] = (20, 70, 140)
            for offset in (0, 1):
                ink = render.impact(image, offset, pos)
                self.assertTrue(np.array_equal(ink[y, x], image[y, x]))
                self.assertFalse(np.array_equal(ink, image))
            self.assertTrue(np.array_equal(render.zoom(image, 1.04, pos)[y, x], image[y, x]))

    def test_sparse_study_uses_source_indices_and_own_proof(self):
        cut = plan(study=True)
        selected = [row for row in cut.samples() if row[0].source == "hood_study" and row[2] in (20, 33)]
        frames = ((str(j), 4, j, False) for j in range(49))
        with patch("hood_study.study", return_value=frames):
            self.assertEqual([image for _, image in render.decode(selected)], ["20", "33"])
        self.assertNotEqual(render.proof_dir(cut), render.proof_dir(plan()))

    def test_preflight_and_compare(self):
        target = Path("raw/raw_s3.mp4")
        for kwargs, message in [
            ({"count": 10}, "need 97"),
            ({"rate": 30}, "expected 24"),
            ({"size": "1080x1440", "count": 1}, "crop to 9:16"),
        ]:
            source(target, **kwargs)
            with self.assertRaisesRegex(ValueError, message):
                render.preflight(plan(), {"raw_s3"})
        source(target, count=11)  # Enough to review impact, too short for a full cut.
        source("raw/raw_s2.mp4")
        render.compare(plan(), (0.7, 0.3), "")
        self.assertEqual(cv2.imread("proof/compare.jpg").shape[:2], (864, 1944))
        self.assertFalse(Path("out").exists())

    @unittest.skipUnless(os.getenv("TEST_FULL_CUT") == "1", "set TEST_FULL_CUT=1 for both 1080p exports")
    def test_real_dual_exports(self):
        for n in range(1, 5):
            source(f"raw/raw_s{n}.mp4")
        for short, name, prefix in [(False, "finish.py", ""), (True, "short.py", "short_")]:
            cut = plan(short)
            pcm = np.random.default_rng(0).normal(0, 0.05, (cut.frames * 2000, 2))
            start = cut.anchors[0] * 2000
            pcm[start : start + 480] *= 3
            wavfile.write("test mix.wav", 48000, pcm.astype("float32"))
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name(name)),
                    "--mix",
                    "test mix.wav",
                    "--keep",
                    "raw_s3",
                    "0",
                ],
                check=True,
            )
            levels = json.loads(Path(f"proof/{prefix}levels.json").read_text())
            self.assertEqual(levels["preview"]["picture"]["frames"], cut.frames)
            events = json.loads(Path(f"proof/{prefix}events.json").read_text())
            self.assertEqual(events["anchors"], cut.anchors)
            print(prefix or "full", levels)


if __name__ == "__main__":
    unittest.main()
