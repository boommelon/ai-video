import json
import unittest
from copy import deepcopy
from pathlib import Path

from action_direction import direct


EXAMPLE = Path(__file__).resolve().parents[1] / "docs/staging/exchange-brief.json"


class DirectionTests(unittest.TestCase):
    def setUp(self):
        self.brief = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_same_stakes_different_detail(self):
        brief = self.brief
        original = deepcopy(brief)
        plan = direct(brief)
        self.assertEqual(brief, original)
        first, middle, turn = brief["shots"]
        self.assertEqual([s["turn"] for s in plan["shots"]], [False, False, True])
        for mode in ("open", "guided"):
            for key in ("intent", "prop", "scale", "direction", "evidence"):
                self.assertIn(brief[key], plan[mode])
            for actor in brief["cast"].values():
                for detail in actor.values():
                    self.assertIn(detail, plan[mode])
            for shot in (first, turn):
                for key in ("action", "response", "result"):
                    self.assertIn(shot[key], plan[mode])
            self.assertNotIn("若提供", plan[mode])
        self.assertNotIn(middle["result"], plan["open"])
        self.assertNotIn("[0,26)", plan["open"])
        self.assertIn(middle["result"], plan["guided"])
        self.assertTrue(any(brief["scale"] in q for q in plan["review"]))

    def test_cut_continuity(self):
        plan = direct(self.brief)
        shots = plan["shots"]
        self.assertNotIn("carry", shots[0])
        self.assertEqual([s["other"] for s in shots], ["青苇", "赤禾", "赤禾"])
        for i, shot in enumerate(shots):
            self.assertIn(f"[{shot['start']},{shot['end']})帧", plan["guided"])
            self.assertIn(shot["prompt"], plan["guided"])
            self.assertIn(shot["focus"], shot["prompt"])
            self.assertTrue(any(shot["watch"] in q for q in plan["review"]))
            if i:
                self.assertEqual(shot["carry"], shots[i-1]["watch"])
                self.assertLess(shot["prompt"].index(shot["carry"]),
                                shot["prompt"].index(shot["action"]))

    def test_untimed_interruption(self):
        plan = direct({
            "intent": "让学徒抢到最后一句", "direction": "师傅在左，学徒在右",
            "cast": {"师傅": {"role": "慢性子", "weakness": "句间换气长"},
                     "学徒": {"role": "急性子", "weakness": "怕对视"}},
            "shots": [{"name": "空当", "lead": "师傅", "action": "吸气",
                       "response": "低头抢答", "result": "师傅把话咽回去",
                       "watch": "师傅半张的嘴合上"}],
            "evidence": "众人转向学徒"
        })
        shot, = plan["shots"]
        self.assertFalse(shot["turn"])
        self.assertNotIn("start", shot)
        self.assertNotIn("end", shot)
        for mode in ("open", "guided"):
            self.assertIn("师傅吸气时，学徒低头抢答", plan[mode])
            self.assertEqual(plan[mode].count("众人转向学徒"), 1)
            self.assertNotIn("帧", plan[mode])

    def test_conditional_references(self):
        for key, purpose in (("board", "核对造型和身份"), ("first_frame", "开场站位"),
                             ("pose_video", "走位和节奏")):
            self.brief["references"] = {key: "试排"}
            plan = direct(self.brief)
            for mode in ("open", "guided"):
                self.assertIn("若提供且支持", plan[mode])
                self.assertIn(purpose, plan[mode])
                self.assertEqual(plan[mode].count("《试排》"), 1)
                self.assertNotIn("已上传", plan[mode])

    def test_incomplete_or_ambiguous_brief(self):
        for path in [("evidence",), ("cast", "赤禾", "weakness"), ("shots", 0, "response"),
                     ("shots", 1, "watch"), ("shots", 2, "end")]:
            brief = deepcopy(self.brief)
            obj = brief
            for part in path[:-1]:
                obj = obj[part]
            key = path[-1]
            del obj[key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                direct(brief)
        for change in ({"cast": {}}, {"shots": []}, {"direction": " "},
                       {"references": {"board": None}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                direct({**self.brief, **change})

    def test_bad_shots(self):
        for change in ({"start": 23}, {"end": 24}, {"start": 24.0}, {"end": None},
                       {"turn": 1}, {"lead": "旁观者"}, {"name": "接住"}):
            brief = deepcopy(self.brief)
            brief["shots"][1].update(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, r"shots\[1\]"):
                direct(brief)
