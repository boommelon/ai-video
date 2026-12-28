from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

import spill


class SpillTests(unittest.TestCase):
    def test_all_integer_inputs_conserve_volume(self):
        for sill in range(1, 8):
            for v in range(41):
                s = spill.split(v, sill)
                self.assertEqual(3*s.near + 2*s.far, v)
                self.assertTrue(0 <= s.far <= s.near <= 8)
                self.assertEqual(s.far > 0, v > sill*3)
                if s.near > sill:
                    self.assertEqual(s.near, s.far)

    def test_when_far_catches_up(self):
        for h in range(1, 8):
            self.assertEqual(spill.split(h*5 - 1, h).far, h - 0.5)
            self.assertEqual(spill.split(h*5, h).far, h)
            self.assertGreater(spill.split(h*5 + 1, h).far, h)

    def test_only_the_sill_differs(self):
        low, high = spill.study([6, 12, 18], [4, 7])
        for a, b in zip(low, high):
            self.assertEqual(a.total, b.total)
        self.assertEqual([(s.near, s.far) for s in low], [(2,0), (4,0), (4,3)])
        self.assertEqual([(s.near, s.far) for s in high], [(2,0), (4,0), (6,0)])

    def test_null_control(self):
        a, b = spill.study([6, 12, 18], [4, 4])
        self.assertEqual(a, b)

    def test_reject_bad_inputs(self):
        for v, h in [(True, 2), (2, True), (3.3, 2), (41, 5), (-1, 2), (8, 8), (0, 0)]:
            self.assertRaises(ValueError, spill.split, v, h)
        for totals, sills in [([1, 2], [4, 7]), ([1, 1, 2], [3, 4]), ([6, 5, 7], [3, 4]),
                             ([3, 4, 6], [3])]:
            self.assertRaises(ValueError, spill.study, totals, sills)

    def test_refuse_draw_on_cloud(self):
        with patch.object(sys, "platform", "linux"):
            self.assertRaises(RuntimeError, spill.proof_sheet, [], None)

    def test_full_tank_exceeds_drawing_clearance(self):
        with patch.object(sys, "platform", "win32"):
            rows = spill.study([2, 4, 40], [3, 7])
            self.assertRaises(ValueError, spill.proof_sheet, rows, None)

    def test_supply_tracks_both_rows(self):
        for row in spill.study([6, 12, 18], [4, 7]):
            self.assertEqual(list(map(spill.source_level, row)), [4, 2, 0])
        for v in range(19):
            for h in range(1, 8):
                s = spill.split(v, h)
                self.assertEqual(3*spill.source_level(s) + 3*s.near + 2*s.far, 18)

    def test_supply_capacity(self):
        self.assertRaises(ValueError, spill.source_level, spill.split(19, 6))

    def test_supply_sheet_format(self):
        with Path(__file__).with_name("supply.png").open("rb") as f:
            header = f.read(24)
        self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", header[16:24]), (1956, 1284))

    def test_delivered_sheet_format(self):
        with Path(__file__).with_name("spill.png").open("rb") as f:
            header = f.read(24)
        self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", header[16:24]), (1956, 876))


if __name__ == "__main__":
    unittest.main()
