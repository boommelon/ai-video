"""Offline regression for the actual 192-frame shot and the exported trace checker."""

import copy
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import check


class MotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = check.load_trace()

    def test_scene_and_saved_trace(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "撞掌 hd.json"
            path.write_text(json.dumps(self.trace), encoding="utf-8")
            self.assertLess(check.audit(check.load_trace(path)), 1e-4)

    def test_blocking_matches_the_final_camera_and_performance(self):
        script = Path(__file__).with_name("motion.js")
        blocking = json.loads(subprocess.check_output(["node", str(script), "--blocking"]))
        self.assertEqual(blocking, self.trace)

    def test_bad_frames(self):
        # Original F103 NDC x put the tip 23 pixels beyond the left edge at 1080.
        for f, key, value, message in [
            (103, "screen", [-1.042414, 0.354221, 0.989101], "F103: staff tip"),
            (106, "screen", self.trace[103]["screen"], "falling arc"),
            (111, "screen", [0, 0, 1.1], "F111: staff tip"),
            (104, "local", [-9, 0, 0], "F103: staff must advance"),
            (108, "local", [0, 0.01, 0], "F108: lost contact"),
            (119, "tip", [0, 14, 0], "counter-push"),
            (123, "local", [0, 0, 0], "F123: expected separation"),
            (123, "local", [1, 0, 0], "F123: expected separation"),
            (45, "tip", [0, float("nan"), 0], "F45: invalid"),
            (177, "f", 176, "F177: missing"),
        ]:
            with self.subTest(f=f, key=key, value=value):
                frames = copy.deepcopy(self.trace)
                frames[f][key] = value
                with self.assertRaisesRegex(ValueError, message):
                    check.audit(frames)


if __name__ == "__main__":
    unittest.main()
