"""Check constrained retiming against a small exhaustive oracle."""

import unittest
from itertools import combinations, pairwise
from math import ceil

from action_cut import Cut, Span


class RescueTest(unittest.TestCase):
    def test_global_optimum_or_impossible(self):
        for rate in (1.25, 1.46, 1.75, 2.0, 2.25):
            span = Span("swing", "A", 5, 6, rate)
            target = tuple(span.source_frame(i) for i in range(span.count))
            interior = range(span.start + 1, target[-1])
            paths = []
            for mid in combinations(interior, span.count - 2):
                path = (span.start, *mid, target[-1])
                if max(b - a for a, b in pairwise(path)) <= ceil(rate):
                    paths.append(path)

            def score(path, target=target):
                return sum((a - b) ** 2 for a, b in zip(path, target, strict=True))

            for pins in combinations(interior, 2):
                valid = [path for path in paths if set(pins).issubset(path)]
                with self.subTest(rate=rate, pins=pins):
                    if not valid:
                        with self.assertRaisesRegex(ValueError, "cannot keep"):
                            span.preserve(pins)
                        continue
                    chosen = span.preserve(pins)
                    self.assertEqual(chosen, span.preserve(reversed(pins)))
                    path = tuple(chosen.source_frame(i) for i in range(chosen.count))
                    self.assertIn(path, valid)
                    self.assertEqual(score(path), min(map(score, valid)))

    def test_invalid_frames_and_ambiguous_shots(self):
        span = Span("swing", "A", 5, 6, 1.5)
        cut = Cut(24, (span, Span("other", "B", 0, 4), Span("second", "A", 12, 8)))
        for frame in (-1, True, 4, 5.0, 12, 20):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                cut.rescue([("A", frame)])
        with self.assertRaises(ValueError):
            cut.rescue([("C", 5)])
        self.assertEqual(cut.rescue([("A", 5), ("A", 5)]), cut)
        with self.assertRaises(ValueError):
            span.preserve([5, 6, 7, 8, 9, 10])

    def test_sparse_changes_on_long_shot(self):
        # A single pin should only move one sample. A full cost table for
        # 12,000 samples would require millions of unreachable alternatives.
        span = Span("run", "A", 0, 12000, 1.5)
        result = span.preserve([9001])
        self.assertIn(9001, result.sampling)
        self.assertEqual(sum(k != span.source_frame(i) for i, k in enumerate(result.sampling)), 1)

    def test_adjacent_spans_share_the_decoder_even_across_a_hold(self):
        for left, right in (
            (Span("hold", "A", 90, 3, freeze=True), Span("move", "A", 1, 66, 1.46)),
            (Span("move", "A", 0, 12, 1.5), Span("hold", "A", 5, 3, freeze=True)),
            (Span("move", "A", 40, 10), Span("pickup", "A", 20, 10)),
        ):
            with self.subTest(left=left), self.assertRaisesRegex(ValueError, "backwards source"):
                Cut(24, (left, right))
        cut = Cut(24, (Span("hold", "A", 1, 3, freeze=True), Span("move", "A", 1, 6)))
        self.assertEqual(cut.locate("A", 1), [0, 1, 2, 3])

    def test_native_head_and_custom_samples(self):
        s = Span("swing", "A", 10, 6, 1.4)
        self.assertEqual(s.native_head(3).sampling[:3], (10, 11, 12))
        for count in (0, 5, 6, 3.0, True):
            with self.assertRaises(ValueError):
                s.native_head(count)
        for samples in ((1, 2, 3), (0, 1, 3), (0, 0, 4), (0, 3, 4), (0, 2.0, 4), [0, 2, 4]):
            with self.assertRaises(ValueError):
                Span("shot", "A", 0, 3, 2.0, sampling=samples)
        with self.assertRaises(ValueError):
            Span("hold", "A", 0, 3, freeze=True).native_head(1)


if __name__ == "__main__":
    unittest.main()
