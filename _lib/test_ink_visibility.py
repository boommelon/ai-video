"""Small synthetic alpha arrays only. No media I/O or rendering."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ink_visibility import InkAudit, Layer


class InkTests(unittest.TestCase):
    def setUp(self):
        self.audit = InkAudit((8, 5), safe=(0, 0, 6, 4))
        self.word = Layer("字", np.ones((1, 5)), 1, 2, protect=True)

    def test_hollow_glyph_and_empty_padding(self):
        hollow = np.array([[0, 255, 0, 255, 0]], np.uint8)
        self.audit.add(0, [Layer("字", hollow, -1, 0, True),
                           Layer("gap", np.ones((1, 1)), 1)])
        report = self.audit.report()
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["objects"]["字"]["min_visible"], 1)
        json.dumps(report, allow_nan=False)

    def test_antialias_mass_and_blocking_layer_clip(self):
        ink = np.array([[255, 85, 0]], np.uint8)
        self.audit.add(0, [Layer("字", ink, 1, 2, True),
                           Layer("bar", np.ones((5, 6)), clip=(2, 2, 3, 3))])
        report = self.audit.report()
        self.assertAlmostEqual(report["objects"]["字"]["min_visible"], .75)
        warning, = report["warnings"]
        self.assertEqual(warning["box_xyxy"], [2, 2, 3, 3])
        self.assertEqual(warning["blocked_by"], ["bar"])
        self.assertAlmostEqual(warning["fraction"], .25)
        np.testing.assert_array_equal(ink, [[255, 85, 0]])

    def test_overlapping_translucent_masks_and_fully_hidden_protector(self):
        full = np.ones((5, 8), bool)
        self.audit.add(2, [self.word, Layer("back", full, opacity=.5),
                           Layer("front", full, opacity=.5)])
        warning, = self.audit.report()["warnings"]
        self.assertEqual(warning["blocked_by"], ["front", "back"])
        self.assertEqual(warning["fraction"], .75)
        self.audit.add(3, [self.word, Layer("back", full, protect=True),
                           Layer("front", full)])
        report = self.audit.report()
        self.assertEqual(report["warnings"][0]["blocked_by"], ["front"])
        self.assertEqual(report["warnings"][0]["fraction"], 1)
        for name in ("字", "back"):
            self.assertEqual(report["objects"][name]["hidden_frames"], 1)
            self.assertEqual(report["objects"][name]["min_visible"], 0)

    def test_canvas_and_dynamic_clip(self):
        ink = np.ones((2, 4))
        for frame, width in enumerate((3, 2, 0)):
            self.audit.add(frame, [Layer("字", ink, -1, -1, True, (0, 0, width, 3))])
            warning, = self.audit.report()["warnings"]
            self.assertEqual(warning["fraction"], (8-width) / 8)
            self.assertEqual(warning["code"], "clipped")
            self.assertEqual(warning["box_xyxy"], [-1, -1, 3, 1])
            self.assertEqual(warning["worst_frame"], frame)
        self.assertEqual(self.audit.report()["objects"]["字"]["hidden_frames"], 1)

    def test_unsafe_only_counts_surviving_ink(self):
        self.audit.add(2, [Layer("word", np.ones((2, 2)), 5, 3, True),
                           Layer("hide", np.ones((1, 1)), 6, 4)])
        report = self.audit.report()
        by_code = {w["code"]: w for w in report["warnings"]}
        self.assertEqual(by_code["occluded"]["fraction"], .25)
        self.assertEqual(by_code["unsafe"]["fraction"], .5)
        self.assertEqual(by_code["unsafe"]["box_xyxy"], [5, 3, 7, 5])
        self.assertEqual(report["objects"]["word"]["min_visible"], .75)

    def test_gap_separates_runs_and_read_does_not_mutate(self):
        for frame in (0, 1, 3, 4, 5):
            layers = [Layer("backdrop", np.ones((5, 8))), self.word]
            if frame != 4:
                layers.append(Layer("edge", np.ones((1, frame+2)), 0, 2))
            self.audit.add(frame, layers)
            if frame == 0:
                first = self.audit.report()
        self.assertEqual(first["warnings"][0]["end"], 1)
        spans = [(w["start"], w["end"], w["worst_frame"]) for w in self.audit.report()["warnings"]]
        self.assertEqual(spans, [(0, 2, 1), (3, 4, 3), (5, 6, 5)])

    def test_expected_missing_empty_faded_and_absent_by_design(self):
        self.audit.add(1, [], expected=["word"])
        self.audit.add(2, [Layer("word", np.zeros((1, 2)))], expected=["word"])
        self.audit.add(3, [Layer("word", np.ones((1, 2)), opacity=0)], expected=["word"])
        self.audit.add(4, [])
        report = self.audit.report()
        self.assertEqual(report["frames"], 4)
        self.assertEqual(report["objects"]["word"]["hidden_frames"], 3)
        self.assertEqual([w["code"] for w in report["warnings"]], ["missing", "empty", "faded"])

    def test_invalid_data_and_nonmonotonic_frames(self):
        with self.assertRaises(ValueError):
            InkAudit((8, 5), safe=(0, 0, 9, 5))
        for mask in (np.array([[np.nan]]), np.zeros((1, 1, 3)), np.array([[1.1]]),
                     np.zeros((2, 0)), np.array([[-1.]]), np.ones((1, 1), int)):
            with self.assertRaises(ValueError):
                self.audit.add(0, [self.word, Layer("cover", mask)])
        for layers in ([self.word, self.word], [Layer("id", self.word.mask, opacity=-1)],
                       [Layer("id", self.word.mask, clip=(0, 3, 1, 2))]):
            with self.assertRaises(ValueError):
                self.audit.add(0, layers)
        self.assertEqual(self.audit.report()["frames"], 0)
        self.audit.add(0, [self.word])
        with self.assertRaises(ValueError):
            self.audit.add(0, [self.word])

    def test_composite_against_independent_pixel_reference(self):
        rng = np.random.default_rng(129)
        for _ in range(30):
            stack = [Layer(str(i), rng.random((6, 8)), *rng.integers(-3, 4, 2),
                           protect=True, opacity=rng.random(), clip=(i, 0, 7, 4))
                     for i in range(3)]
            audit = InkAudit((8, 5))
            audit.add(0, stack)
            remaining = np.zeros(3)
            for x in range(8):
                for y in range(5):
                    pixel = np.zeros(3)
                    for i, layer in enumerate(stack):
                        u, v = x - layer.x, y - layer.y
                        if i <= x < 7 and y < 4 and 0 <= u < 8 and 0 <= v < 6:
                            alpha = layer.mask[v, u] * layer.opacity
                            pixel *= 1 - alpha
                            pixel[i] = alpha
                    remaining += pixel
            report = audit.report()
            json.dumps(report, allow_nan=False)
            for i, layer in enumerate(stack):
                self.assertAlmostEqual(report["objects"][str(i)]["min_visible"],
                                       remaining[i] / layer.mask.sum())


if __name__ == "__main__":
    unittest.main()
