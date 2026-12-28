"""Offline regression for the actual 192-frame shot and the exported trace checker."""

import copy
import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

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
        full = [{k: v for k, v in row.items() if k != "occluded"} for row in self.trace]
        self.assertEqual(blocking, full)
        self.assertLess(check.audit(blocking), check.EPSILON)

    def test_sightlines_cover_the_set_not_just_projection(self):
        # Before the set correction the returning camera crossed a box.
        # All three projections were still in frame. Replay each prior hit.
        for f, distances in ((126, (1.359, 1.582, 0.704)), (127, (0.186, 0.186, 0.200))):
            self.assertEqual(self.trace[f]["occluded"], {})
            frames = copy.deepcopy(self.trace)
            frames[f]["occluded"] = {
                name: {"part": "BoxGeometry", "distance": d}
                for name, d in zip(("face", "waist", "staff"), distances, strict=True)
            }
            with self.assertRaisesRegex(ValueError, f"F{f}: occluded.*BoxGeometry"):
                check.audit(frames)

    def test_legacy_trace_and_partial_data(self):
        legacy = [
            {k: r[k] for k in ("f", "tip", "screen", "local", "camera", "look", "fov", "roll")}
            for r in self.trace
        ]
        legacy[127]["screen"] = [-1.2, 0, 0.98]  # original release left the frame
        self.assertLess(check.audit(legacy), check.EPSILON)
        legacy[108]["local"] = [0.1, 0, 0]
        with self.assertRaisesRegex(ValueError, "lost contact"):
            check.audit(legacy)
        for name in ("headScreen", "dent", "grips", "occluded"):
            frames = copy.deepcopy(self.trace)
            del frames[127][name]
            with self.assertRaisesRegex(ValueError, "F127:"):
                check.audit(frames)

    def test_entire_wide_shot_including_boot_and_staff_passes(self):
        wide = self.trace[check.WIDE :]
        self.assertEqual(len(wide), 60)
        for row in wide:
            self.assertEqual(row["occluded"], {})
            self.assertIn("fighterBounds", row)
        # The earlier rig had landmark positions only. The old F170 camera
        # projected the tip below the bottom; F181 missed it on the right.
        older = [{k: v for k, v in row.items() if k != "fighterBounds"} for row in self.trace]
        self.assertLess(check.audit(older), check.EPSILON)
        for f, name, point, label in [
            (170, "screen", [0, 1 - 2081.89 / 960, 0.99], "staff tip"),
            (181, "screen", [1081.54 / 540 - 1, 0, 0.99], "staff tip"),
            (191, "feet", [[-34.71 / 540 - 1, 0, 0.99], older[191]["feet"][1]], "foot"),
            (132, "occluded", {"face": {"part": "BoxGeometry"}}, "occluded"),
            (0, "bodyScreen", [0, -0.98, 0.99], "waist"),
        ]:
            with self.subTest(f=f):
                frames = copy.deepcopy(older)
                frames[f][name] = point
                with self.assertRaisesRegex(ValueError, f"F{f}: {label}"):
                    check.audit(frames)

    def test_wide_mesh_can_clip_even_when_all_landmarks_pass(self):
        frames = copy.deepcopy(self.trace)
        frames[161]["fighterBounds"][0][0] = -0.96
        with self.assertRaisesRegex(ValueError, "F161: fighter mesh"):
            check.audit(frames)
        frames = copy.deepcopy(self.trace)
        del frames[191]["fighterBounds"]
        with self.assertRaisesRegex(ValueError, "F191: invalid fighterBounds"):
            check.audit(frames)

    def test_pressure_and_arm_failures_while_contact_stays_exact(self):
        frames = copy.deepcopy(self.trace)
        for row in frames:
            row["dent"] = 0
        with self.assertRaisesRegex(ValueError, "two distinct palm dents"):
            check.audit(frames)
        frames = copy.deepcopy(self.trace)
        pose = frames[check.CONTACT]
        # Shoulders move towards both hands, eliminating the compression beat.
        for shoulder, grip in zip(pose["shoulders"], pose["grips"], strict=True):
            shoulder[:] = [(x + y) / 2 for x, y in zip(shoulder, grip, strict=True)]
        with self.assertRaisesRegex(ValueError, "elbow flexion"):
            check.audit(frames)
        frames = copy.deepcopy(self.trace)
        frames[check.CONTACT]["grips"][1][2] += 0.01
        with self.assertRaisesRegex(ValueError, "off the staff axis"):
            check.audit(frames)
        frames = copy.deepcopy(self.trace)
        frames[check.CONTACT]["shoulders"][0][2] -= 0.2
        with self.assertRaisesRegex(ValueError, "arm reach"):
            check.audit(frames)
        frames = copy.deepcopy(self.trace)
        pose = frames[check.COMPRESSION]
        # Shift both hands together along the shaft, leaving their spacing intact.
        for grip in pose["grips"]:
            grip[:] = [a + 0.01 * (b - a) for a, b in zip(grip, pose["tip"], strict=True)]
        with self.assertRaisesRegex(ValueError, "grip slid"):
            check.audit(frames)

    def test_bad_frames(self):
        # Original F103 NDC x put the tip 23 pixels beyond the left edge at 1080.
        for f, key, value, message in [
            (84, "headScreen", [0, 1.1, 0.99], "F84: head"),
            (131, "bodyScreen", [0, 0, 1.1], "F131: waist"),
            (127, "screen", [-1.2, 0, 0.98], "F127: staff tip"),
            (107, "dent", 0.07, "outside contact"),
            (111, "pelvis", self.trace[108]["pelvis"], "pelvis"),
            (109, "palm", self.trace[108]["palm"], "world palm"),
            (126, "grips", [[0, 0, 0]], "F126: invalid grips"),
            (120, "shoulders", [[0, 0, 0], [0, 0, float("nan")]], "F120: invalid shoulders"),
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
