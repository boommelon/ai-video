"""Check real-time exposure coverage and all feasible small pin placements."""
from itertools import combinations
import unittest

from take_ingest import cadence


class Cadence(unittest.TestCase):
    def test_all_source_exposures_survive_upconversion(self):
        for rate in (8, 10, 15, 16, 24, 25, 30, 50, 60):
            for target in (24, 25, 30, 48, 50, 60):
                if target < rate:
                    continue
                for n in (1, 5, 20, 32, 49, 61, 121):
                    mapping, pins = cadence(n, rate, target, list(range(n)))
                    self.assertEqual(len(mapping), n*target//rate)
                    self.assertEqual(sorted(set(mapping)), list(range(n)))
                    self.assertTrue(all(j*rate < (i+1)*target and (j+1)*rate > i*target
                                        for j, i in enumerate(mapping)))
                    for pin in pins:
                        frame = pin["source"]
                        a, b = pin["start"], pin["stop_exclusive"]
                        self.assertEqual(mapping[a:b], [frame]*(b-a))
        mapping, _ = cadence(24000, "24000/1001", 24)
        self.assertEqual(len(mapping), 24024)

    def test_pins_use_only_overlapping_exposures_and_never_lose_a_legal_solution(self):
        for source, target in ((60, 24), (30, 24), (25, 24), (60, 30), (48, 30)):
            for count in range(3, 10):
                n = count*target//source
                for k in range(min(n+1, 3)+1):
                    for pins in combinations(range(count), k):
                        possible = any(all(j*source < (i+1)*target and (j+1)*source > i*target
                                           for i, j in zip(pins, placed))
                                       for placed in combinations(range(n), k))
                        if not possible:
                            with self.assertRaisesRegex(ValueError, "cannot preserve"):
                                cadence(count, source, target, pins)
                            continue
                        mapping, _ = cadence(count, source, target, pins)
                        self.assertTrue(set(pins) <= set(mapping))
                        self.assertEqual(mapping, sorted(set(mapping)))
                        self.assertTrue(all(j*source < (i+1)*target and (j+1)*source > i*target
                                            for j,i in enumerate(mapping)))

    def test_invalid_cadences_and_pins(self):
        for rate in (0, True, "0/1", "1/0", "bad", "nan", "inf", 2):
            with self.assertRaises(ValueError):
                cadence(12, rate, 24)
        for pins in ([-1], [0, 0], [True], [2.1], [12]):
            with self.assertRaises(ValueError):
                cadence(12, 24, 24, pins)
        with self.assertRaisesRegex(ValueError, "full target frame"):
            cadence(1, 60, 24)


if __name__ == "__main__":
    unittest.main()
