import ast
import json
import unittest
from pathlib import Path

from screen_trace import KINDS, inspect_trace

HERE = Path(__file__).resolve().parent


def sample():
    return json.loads((HERE / "gate_trace.json").read_text(encoding="utf-8"))


def layer(name, role, x, width, **extra):
    return dict(id=name, role=role, keys=[[0, x, 0, width, 10]], **extra)


def issues(*tracks):
    result = inspect_trace(dict(fps=25, frames=1, canvas=[100, 100], tracks=tracks))
    return {w["code"]: w for w in result["warnings"]}


class ScreenTraceTest(unittest.TestCase):
    def test_contract_matches_soundscape(self):
        source = HERE.parents[3] / "_lib" / "soundscape_v44.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        kinds = set()
        for node in tree.body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in (
                    "V43_SFX_KINDS", "V44_SFX_KINDS"):
                kinds.update(ast.literal_eval(node.value.args[0]))
        self.assertEqual(kinds, KINDS)

    def test_fixture_and_call_is_pure(self):
        original = sample()
        result = inspect_trace(original)
        self.assertEqual(original, sample())
        self.assertEqual(inspect_trace(original), result)
        self.assertEqual(result["events"], [dict(frame=24, t_peak=.8, source="pin",
                                                rule="crossing", kind="servo_microstep", gain=.3)])
        self.assertEqual([(r["code"], r["start"], r["end"], r["fraction"]) for r in result["warnings"]],
                         [("text_overlap", 17, 28, 1), ("peak_hidden", 30, 45, 1),
                          ("text_fragment", 30, 45, .375)])

    def test_masks_union_and_fully_replaced_text(self):
        text = layer("old", "text", 0, 100)
        a = layer("a", "solid", 0, 40)
        b = layer("b", "solid", 30, 60)
        self.assertAlmostEqual(issues(text, a, b)["text_fragment"]["fraction"], .9)
        self.assertFalse(issues(text, a, b, layer("c", "solid", 90, 10)))

    def test_visible_text_not_raw_bboxes(self):
        a, b = layer("old", "text", 0, 60), layer("new", "text", 40, 45)
        self.assertEqual(set(issues(a, layer("plate", "solid", 40, 20), b)), {"text_fragment"})
        a["clip"] = [0, 0, 40, 10]
        self.assertEqual(set(issues(a, b)), {"text_clipped"})
        self.assertFalse(issues(b, layer("off", "solid", 30, 60, clip=[0, 0, 40, 10])))

    def test_peak_layer_order_and_edge_contact(self):
        peak, tag = layer("p", "peak", 51, 1), layer("t", "text", 50, 20)
        self.assertIn("peak_label_overlap", issues(peak, tag))
        self.assertFalse(issues(tag, peak))
        self.assertFalse(issues(layer("a", "text", 0, 50), tag))

    def test_separate_single_frame_hits_are_not_one_long_hit(self):
        data = sample()
        data["tracks"][2]["keys"] = [[i, x, 80, 20, 20] for i, x in enumerate([300, 500, 300])]
        hits = [w for w in inspect_trace(data)["warnings"] if w["code"] == "text_overlap"]
        self.assertEqual([(w["start"], w["end"]) for w in hits], [(0, 1), (2, 3)])

    def test_negative_crossing_cooldown_and_independent_rules(self):
        data = sample()
        data["tracks"][0]["keys"] = [[i, x, 20, 10, 10] for i, x in enumerate([300, 290, 290, 310, 280])]
        r = data["rules"][0]
        r.update(direction=-1, gap_frames=4)
        data["rules"].append(dict(r, id="second", gap_frames=3))
        result = inspect_trace(data)
        self.assertEqual([e["frame"] for e in result["events"]], [1, 1, 4])
        self.assertEqual(result["suppressed"], [dict(frame=4, rule="crossing", reason="gap_frames")])

    def test_hidden_or_muted_no_cue(self):
        data = sample()
        data["tracks"][0]["clip"] = [0, 0, 30, 30]
        self.assertEqual(inspect_trace(data)["suppressed"][0]["reason"], "hidden")
        data = sample()
        data["rules"][0]["gain"] = 0
        self.assertEqual(inspect_trace(data)["suppressed"][0]["reason"], "muted")

    def test_blank_is_silent(self):
        data = sample()
        del data["rules"]
        self.assertFalse(inspect_trace(data)["events"])

    def test_corrupt_inputs(self):
        data = sample()
        for bad in (dict(data, fps=0), dict(data, frames=22), dict(data, tracks=data["tracks"] * 2),
                    dict(data, rules=[dict(data["rules"][0], kind="unknown")]),
                    dict(data, rules=[dict(data["rules"][0], gain=float("nan"))])):
            with self.assertRaises(ValueError):
                inspect_trace(bad)


if __name__ == "__main__":
    unittest.main()
