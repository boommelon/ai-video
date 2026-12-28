"""Check the published contrasts, integer placements and a dry contact mix."""

from fractions import Fraction
from importlib.util import find_spec
import json
from pathlib import Path
from random import Random
import subprocess
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE.parent / "tools"), *sys.path]):
    import perception_evidence as evidence


def double_hit(**changes):
    options = dict(fps=24, shot=(36, 70), target=48, others=[41, 56, 65],
                   layer=[44, 48, 54, 58], step=2)
    return evidence.plan(**(options | changes))


def measured_hits(layer):
    """Two unit-radius discs on twos. The second travels to a stop at x=7."""
    start, *_, end = layer
    frames = []
    previous = (False, False)
    for frame in range(start, end):
        t = (frame - start) // 2 * 2 - 4
        a, b = min(t, 0) - 2, min(max(t, 0), 6)
        touching = (b - a == 2, b + 1 == 7)
        if any(now and not old for now, old in zip(touching, previous)):
            frames.append(frame)
        previous = touching
    return frames


class PerceptionTests(unittest.TestCase):
    def test_published_summaries(self):
        result = evidence.study()
        first = result["scholl_2002_exp1"]
        self.assertEqual(first["compatible_launch_counts"], {"alone": 30, "launch": 258})
        self.assertEqual(first["launch_minus_alone_pp"], 81.429)
        self.assertEqual(first["min_people_increased"], 12)
        self.assertEqual(first["min_people_switched_majority"], 9)
        self.assertEqual(result["choi_2006_exp2_paired_dz"],
                         {"90": 0.684, "180": 1.033, "270": 0.586})

    def test_cli_second_hit_lands_on_another_beat_if_shifted_by_two(self):
        cmd = [sys.executable, "-B", evidence.__file__, "plan", "--fps", "24",
               "--shot", "36", "70", "--target", "48", "--others", "41", "56", "65",
               "--layer", "44", "48", "54", "58", "--step", "2"]
        result = json.loads(subprocess.check_output(cmd))
        self.assertEqual(result["current"], result["sync"])
        self.assertEqual(result["early"]["layer"], [42, 46, 52, 56])
        self.assertEqual(result["early"]["offset_ms"], -83.333)
        self.assertEqual(result["late"]["layer"], [48, 52, 58, 62])
        self.assertEqual(result["late"]["closest_fixed_moving"], [[56, 58]])
        self.assertEqual(result["late"]["gap_frames"], 2)
        self.assertEqual(double_hit(step=1)["late"]["closest_fixed_moving"],
                         [[56, 53], [56, 59]])

    def test_onsets_from_disc_geometry(self):
        fixed = {41, 48, 56, 65}
        self.assertEqual(fixed.intersection(measured_hits([46, 50, 56, 60])), {56})
        for name, row in double_hit().items():
            hits = measured_hits(row["layer"])
            self.assertEqual(hits, row["layer"][1:-1])
            self.assertEqual(fixed.intersection(hits), {48} if name in ("current", "sync") else set())

    def test_no_fake_alignment_or_separation(self):
        self.assertIsNone(double_hit(target=49)["sync"])
        locked = double_hit(shot=(44, 58), others=[])
        self.assertIsNone(locked["early"])
        self.assertIsNone(locked["late"])
        self.assertIsNone(double_hit(others=list(range(36, 70)))["late"])
        self.assertIsNone(double_hit(target=36)["sync"])
        self.assertEqual(double_hit(fps="24000/1001")["late"]["offset_ms"], 166.833)

    def test_reject_invalid_clocks_and_layers(self):
        for bad in [dict(fps=x) for x in (0, -1, "nan", "5/0", True)] + [
                dict(step=0), dict(step=1.5), dict(layer=[45, 58]),
                dict(layer=[35, 48, 58]), dict(layer=[44, 54, 48, 58]),
                dict(layer=[44, 48, 48]), dict(target=70), dict(others=[False])]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                double_hit(**bad)

    def test_against_exhaustive_placements(self):
        rng = Random(41)
        for _ in range(500):
            stop = rng.randrange(6, 80)
            first, end = sorted(rng.sample(range(stop + 1), 2))
            hits = sorted(rng.sample(range(first, end), min(end - first, rng.randint(1, 4))))
            fixed = rng.sample(range(stop), rng.randint(1, 6))
            step = rng.randint(1, 4)
            result = evidence.plan(fps=30, shot=(0, stop), target=fixed[0],
                                   layer=[first, *hits, end], others=fixed[1:], step=step)
            valid = [s for s in range(-first, stop - end + 1) if s % step == 0]
            sync = fixed[0] - hits[0]
            self.assertEqual(result["sync"] is not None, sync in valid)
            for name, side in (("early", -1), ("late", 1)):
                choices = []
                for s in valid:
                    gap = min(abs(a - b - s) for a in fixed for b in hits)
                    if gap and (s - sync) * side > 0:
                        choices.append((gap, -abs(s), -s))
                row = result[name]
                if choices:
                    gap, _, negative_shift = max(choices)
                    self.assertEqual((row["gap_frames"], row["shift_frames"]),
                                     (gap, -negative_shift))
                else:
                    self.assertIsNone(row)

    @unittest.skipUnless(find_spec("numpy"), "contact_mix needs numpy")
    def test_real_mixer_places_both_impulses_on_shifted_frames(self):
        import numpy as np
        with patch.object(sys, "path", [str(HERE), *sys.path]):
            from contact_mix import mix

        fps = Fraction(24000, 1001)
        hits = measured_hits(double_hit(fps=fps)["early"]["layer"])
        cues = [dict(object="disc", ordinal=i, frame=f, kind="tap", gain=1.,
                     pan=-1., source="layer", audible=True) for i, f in enumerate(hits)]
        audio, _ = mix(np.zeros((120000, 2)), cues, {"tap": np.ones(1)}, fps=fps, sr=48000)
        self.assertEqual(np.flatnonzero(audio[:, 0]).tolist(), [92092, 104104])


if __name__ == "__main__":
    unittest.main()
