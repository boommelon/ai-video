"""Disposable marks through the real track -> camera -> native picture path."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from camera_engine import frames_at_rate
from framing import _frame_inputs
from framing_tracking import _match, track_regions
from media_tools import find_ffmpeg
import production
import studio


class Tracking(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="取景 "))).resolve()
        self.source = self.root / "反向 标记.mp4"
        self.size = [160, 90]
        self.target = [90, 160]
        self.seeds = dict(source=self.size, target=self.target, safe=[.05, .05, .85, .80],
                          max_pan=18, by_shot={})
        self.name = "production.json"

    def fixture(self, positions, split):
        # One unselected head frame. Some frames may have zero or two identical markers.
        data = np.full((len(positions)+1, 90, 160, 3), 24, dtype=np.uint8)
        for frame, marks in enumerate(positions, start=1):
            for x in marks:
                data[frame, 32:44, x:x+12] = 235
        subprocess.run([find_ffmpeg(), "-nostdin", "-v", "error", "-filter_threads", "1",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "160x90", "-framerate", "24",
                        "-i", "pipe:0", "-threads", "1", "-c:v", "libx264", "-crf", "10",
                        "-pix_fmt", "yuv420p", str(self.source)], check=True, input=data.tobytes())
        slices = {"a": (0, split), "b": (split, len(positions))}
        board = dict(project_id="demo", fps=24, aspect_ratio="16:9", shots=[
            dict(shot_id=s, duration_s=(end-start)/24, subject_action=s)
            for s, (start, end) in slices.items()])
        spec = dict(board="board.json", shots={s: dict(backend="local") for s in slices},
                    backends=dict(local=dict(revision="1", fps=[24], aspects=["16:9"], controls=[])))
        studio.write_json(self.root/"board.json", board)
        studio.write_json(self.root/self.name, spec)
        for sid, (start, _) in slices.items():
            job = production.claim(self.root, self.name, sid)["job"]
            production.accept(self.root, self.name, job, self.source.name, start+1, "mark")
            self.seeds["by_shot"][sid] = [self.mark(positions[start][0])]
        self.job = job

    @staticmethod
    def mark(x, **options):
        return dict(id="label", box=[x-2, 30, x+14, 46], feature=[x, 32, x+12, 44],
                    radius=18, **options)

    def cli(self, *args, error=None):
        call = subprocess.run([sys.executable, studio.__file__, str(self.root), *args],
                              capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(call.returncode, 0)
            self.assertIn(error, call.stderr)
            return
        self.assertEqual(call.returncode, 0, call.stderr)
        return json.loads(call.stdout)

    def run_tracker(self, error=None):
        studio.write_json(self.root/"seeds.json", self.seeds)
        return self.cli("production", "track", "--regions", "seeds.json", "--out", "regions.json",
                        error=error)

    def count_white(self, name, regions):
        self.cli("production", "picture", "--regions", regions, "--size", "90", "160", "--out", name)
        with frames_at_rate(self.root/name, self.target, 24, native_start=0) as read:
            return [np.count_nonzero(np.asarray(im)[:, :, 0] > 180) for im in iter(read, None)]

    def test_reversal_preserved_across_cuts_and_trim_invalidates_track(self):
        xs = [8, 24, 40, 56, 72, 56, 40, 24, 8, 132, 118, 104, 118, 132]
        self.fixture([[x] for x in xs], 9)
        self.assertEqual(self.run_tracker()["tracks"], 2)
        self.run_tracker(error="already exists")
        doc = studio.read_json(self.root/"regions.json")
        rows, cuts = _frame_inputs(doc)
        self.assertEqual(cuts, [9])
        self.assertEqual([row[0]["box"][0] for row in rows], [x-2 for x in xs])
        self.assertEqual([[k["frame"] for k in t["keys"]] for t in doc["tracks"]], [[0,4,8],[9,11,13]])
        self.assertTrue(self.cli("frame-plan", "regions.json")["ok"])
        kept = self.count_white("tracked.mp4", "regions.json")
        self.assertEqual(len(kept), len(xs))
        self.assertGreater(min(kept), 300)
        for track in doc["tracks"]:
            track["keys"].pop(1)
        studio.write_json(self.root/"ends.json", doc)
        self.assertEqual(self.count_white("ends.mp4", "ends.json")[4], 0)
        self.assertEqual(production.plan(self.root, self.name)["attempts"], 2)
        production.revise(self.root, self.name, self.job, "one frame earlier", start=9)
        self.cli("production", "picture", "--regions", "regions.json", "--size", "90", "160",
                 "--out", "wrong.mp4", error="stale tracked regions")
        self.assertFalse((self.root/"wrong.mp4").exists())

    def test_occlusion_resumes_only_with_an_explicit_new_seed(self):
        self.fixture([[10], [18], [], [80], [72], [120]], 5)
        self.run_tracker(error="a/label at local F2 (source F3, edit F2): lost detail")
        self.assertFalse((self.root/"regions.json").exists())
        self.seeds["by_shot"]["a"] = [self.mark(10, end_frame_exclusive=2), self.mark(80, frame=3),
                                       dict(id="title", radius=0, box=[50, 60, 96, 70])]
        self.run_tracker()
        rows, _ = _frame_inputs(studio.read_json(self.root/"regions.json"))
        self.assertEqual([r["id"] for r in rows[2]], ["title"])
        self.assertEqual(rows[4][0]["box"][0], 70)
        self.assertEqual(rows[4][1]["box"], rows[0][1]["box"])
        self.seeds["by_shot"]["a"] = self.seeds["by_shot"]["a"][1:]
        board = production.conform(self.root, self.name)
        with patch("framing_tracking.frames_at_rate", wraps=frames_at_rate) as decoder:
            new = track_regions(self.root, board, self.seeds)
        decoder.assert_called_once_with(self.source, self.size, 24, count=2, native_start=4)
        self.assertEqual(_frame_inputs(new)[0][2:], rows[2:])

    def test_ambiguous_or_invalid_seeds_are_not_silently_interpolated(self):
        self.fixture([[28], [16, 40], [76]], 2)
        self.run_tracker(error="ambiguous detail")
        self.assertFalse((self.root/"regions.json").exists())
        board = production.conform(self.root, self.name)
        for mark in (dict(radius=False), dict(feature=[1, 1, 8, 8]),
                     dict(frame=-1), dict(end_frame_exclusive=3), dict(raduis=5)):
            self.seeds["by_shot"]["a"] = [dict(self.mark(28), **mark)]
            with self.subTest(mark=mark), self.assertRaises(ValueError):
                track_regions(self.root, board, self.seeds)
        del self.seeds["by_shot"]["a"]
        with self.assertRaisesRegex(ValueError, "per shot"):
            track_regions(self.root, board, self.seeds)

    def test_match_respects_colour_and_clipped_search_window(self):
        image = np.zeros((18, 20, 3), dtype=np.uint8)
        image[:6, :8] = (200, 0, 0)
        image[:6, 12:] = (0, 200, 0)
        self.assertEqual(_match(image, image[:6, :8], (9, 4), 12), (0, 0))
        self.assertEqual(_match(image, image[:6, 12:], (9, 4), 12), (12, 0))


if __name__ == "__main__":
    unittest.main()
