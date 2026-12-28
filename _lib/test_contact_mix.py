"""Tiny synthetic PCM. No files, codecs or external tools."""
from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contact_mix import mix


def contact(i=0, **overrides):
    e = dict(object="bell", ordinal=i, frame=0, kind="hit", gain=1.,
             pan=-1., audible=True, source="contact/edge")
    return {**e, **overrides}


class MixTests(unittest.TestCase):
    def setUp(self):
        self.dry = np.zeros((7, 2), np.float32)
        self.sounds = {"hit": np.array([1., -.5, .2]), "tap": np.array([.3])}

    def run_mix(self, *events):
        stereo, rows = mix(self.dry, events, self.sounds, fps=2, sr=4)
        json.dumps(rows, allow_nan=False)
        return stereo, rows

    def test_unclipped_copy_sample_zero_and_equal_power(self):
        self.dry[:] = .5
        stereo, rows = self.run_mix(contact(gain=2), contact(1, frame=2, pan=0))
        self.assertEqual(stereo[0].tolist(), [2.5, .5])
        np.testing.assert_allclose(stereo[4:] - .5, self.sounds["hit"][:, None] *
                                   np.full((1, 2), 1/np.sqrt(2)))
        self.assertEqual(rows[1]["sample"], 4)
        self.assertEqual(rows[1]["length"], 3)
        self.assertEqual(rows[1]["source"], "contact/edge")
        self.assertEqual(rows[1]["tail_trimmed"], 0)
        np.testing.assert_array_equal(self.dry, .5)
        np.testing.assert_array_equal(self.sounds["hit"], [1., -.5, .2])

    def test_idempotent_by_object_and_ordinal(self):
        first = contact()
        stereo, rows = self.run_mix(first, first.copy(), contact(object="other"), contact(1))
        self.assertEqual(stereo[0, 0], 3)
        self.assertEqual([r["status"] for r in rows], ["mixed", "duplicate", "mixed", "mixed"])
        self.assertEqual(rows[1]["length"], 0)
        self.assertEqual(first, contact())
        with self.assertRaisesRegex(ValueError, "conflicting contact"):
            self.run_mix(first, contact(frame=1))

    def test_explicit_merge_only_same_group_and_frame(self):
        stereo, rows = self.run_mix(
            contact(0, merge="a", kind="tap", gain=2),
            contact(1, merge="a", pan=1), contact(2, merge="a"),
            contact(3, merge="a", frame=2), contact(4, merge="b"), contact(5))
        self.assertEqual([r["status"] for r in rows],
                         ["merged", "mixed", "merged", "mixed", "mixed", "mixed"])
        self.assertEqual(stereo[0].tolist(), [2, 1])
        self.assertEqual(stereo[4].tolist(), [1, 0])

    def test_missing_muted_and_past_end_are_not_mixed(self):
        self.sounds["quiet"] = np.zeros(1)
        stereo, rows = self.run_mix(contact(0, merge="a", kind="missing"),
                                    contact(1, merge="a", audible=False),
                                    contact(2, merge="a", gain=0),
                                    contact(3, kind="quiet"),
                                    contact(4, frame=4), contact(5, merge="a", kind="tap"))
        self.assertEqual([r["status"] for r in rows],
                         ["missing", "muted", "muted", "muted", "out_of_range", "mixed"])
        self.assertAlmostEqual(stereo.sum(), .3)
        self.assertEqual(sum(r["length"] for r in rows), 1)

    def test_tail_clipping_affects_peak_rank(self):
        self.sounds["late"] = np.array([.2, 2.])
        stereo, rows = self.run_mix(contact(0, frame=3, kind="late", merge="end"),
                                    contact(1, frame=3, merge="end", pan=1))
        self.assertEqual(rows[0]["status"], "merged")
        self.assertEqual(rows[1]["length"], 1)
        self.assertEqual(rows[1]["tail_trimmed"], 2)
        self.assertEqual(stereo[-1].tolist(), [0, 1])
        self.assertEqual(stereo.shape, self.dry.shape)

    def test_absolute_rational_clock_and_numpy_fields(self):
        events = (contact(np.int64(i), frame=i, pan=np.float32(1), audible=np.bool_(True))
                  for i in range(5))
        _, rows = mix(self.dry, events, self.sounds, fps=Fraction(8, 3), sr=4)
        self.assertEqual([r["sample"] for r in rows], [0, 2, 3, 4, 6])
        json.dumps(rows, allow_nan=False)

    def test_invalid_pcm(self):
        for bad in (np.array([]), np.ones((1, 1)), np.array([np.nan]),
                    np.array([np.inf]), np.array([1], np.int16)):
            self.sounds["hit"] = bad
            with self.assertRaises(ValueError):
                self.run_mix(contact())
        for bad in (np.zeros((0, 2)), np.ones((3, 1)), np.ones(3),
                    np.array([[0, np.nan]]), np.ones((2, 2), np.int16)):
            with self.assertRaises(ValueError):
                mix(bad, [], {}, fps=1, sr=1)

    def test_invalid_fields_and_clock(self):
        for field, value in [("ordinal", -1), ("frame", True), ("frame", -1),
                             ("gain", np.inf), ("gain", -1), ("pan", 1.1),
                             ("pan", np.nan), ("audible", 1), ("merge", ""),
                             ("source", " "), ("object", ""), ("kind", None)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_mix(contact(**{field: value}))
        for fps, sr in [(0, 4), (np.inf, 4), (2, 0), (2, 4.5), (True, 4)]:
            with self.assertRaises(ValueError):
                mix(self.dry, [], {}, fps=fps, sr=sr)

    def test_no_events_and_float_overflow(self):
        stereo, rows = self.run_mix()
        self.assertFalse(np.shares_memory(stereo, self.dry))
        self.assertEqual(rows, [])
        with self.assertRaisesRegex(ValueError, "overflows"):
            self.run_mix(contact(gain=1e308), contact(1, gain=1e308))


if __name__ == "__main__":
    unittest.main()
