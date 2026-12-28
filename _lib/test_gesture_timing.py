from itertools import combinations
import unittest

from gesture_timing import exposure_keys, phase


class TimingTests(unittest.TestCase):
    def test_analytic_and_measured_profiles(self):
        for name in ["linear", "smooth", "minimum_jerk", "reach", "withdraw", "drive", "turn"]:
            trace = [phase(i/128, name) for i in range(129)]
            self.assertEqual((trace[0], trace[-1]), (0., 1.))
            self.assertEqual(sorted(trace), trace)
        self.assertGreater(phase(.5, "drive"), phase(.5, "reach"))
        for t, name in [(-.01, "reach"), (1.01, "turn"), (0., "unknown")]:
            with self.assertRaises(ValueError):
                phase(t, name)

    def test_weights_and_pins_match_exhaustive_search(self):
        path = [0., 1., 2., 3., 11., 10., 9., 7., 6., 5.]
        def cost(poses):
            return sum((p - path[max(x for x in poses if x <= i)])**2 for i, p in enumerate(path))

        for pin in ([], [1, 6], [7], [5, 8]):
            for count in range(4, 10):
                valid = [(0, *s, 9) for s in combinations(range(1, 9), count-2)]
                valid = [v for v in valid if set(pin) <= set(v) and
                         all(j-i <= 3 for i,j in zip(v, v[1:], strict=False))]
                if not valid:
                    with self.assertRaises(ValueError):
                        exposure_keys([[p] for p in path], count, pin=pin)
                    continue
                chosen = exposure_keys([[p] for p in path], count, pin=pin)
                self.assertIn(tuple(chosen), valid)
                self.assertEqual(cost(chosen), min(map(cost, valid)))

    def test_impossible_budget_and_corrupt_data(self):
        for path, count, pin in [([[1]]*5, 2, []), ([[1]]*5, 3, [1, 2]),
                                 ([[0],[1,2]], 2, []), ([[1],[float('nan')]], 2, []),
                                 ([[1]]*4, 3, [True])]:
            with self.assertRaises(ValueError):
                exposure_keys(path, count, pin=pin, max_hold=2)


if __name__ == "__main__":
    unittest.main()
