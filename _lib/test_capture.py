"""Capture handles, masks and measured slips through the local production queue."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from generation_plan import compile_plan
import production as prod


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="入剪 时钟 "))).resolve()
        self.name = "jobs.json"
        self.board = dict(project_id="switch", fps=24, aspect_ratio="16:9",
                          shots=[dict(shot_id="one", subject_action="tap", duration_s=.75,
                                      local_events=[dict(name="click", frame=3)])])
        self.mode = dict(revision="test", fps=[24], aspects=["16:9"], durations_s=[8, 4, 6],
                         reference_durations_s=[8], controls=["object", "first", "last", "overlay"])
        self.shot = dict(backend="test")
        self.spec = dict(shots={"one": self.shot}, assets={}, backends={"test": self.mode})

    def plan(self):
        return compile_plan(self.board, self.spec, self.root)["shots"][0]

    def save(self):
        (self.root/"board.json").write_text(json.dumps(self.board))
        (self.root/self.name).write_text(json.dumps(dict(self.spec, board="board.json")))

    def asset(self, role):
        (self.root/role).write_bytes(role.encode())
        self.spec["assets"][role] = dict(role=role, file=role)
        self.shot.setdefault("refs", []).append(role)

    def test_short_edit_and_backend_have_distinct_clocks(self):
        self.assertFalse(self.plan()["ready"])
        self.shot["handles"] = [2, 4]
        original = deepcopy(self.spec)
        planned = self.plan()
        self.assertTrue(planned["ready"], planned["issues"])
        req = planned["request"]
        self.assertEqual((req["start_frame"], req["end_frame_exclusive"], req["duration_frames"]), (0, 18, 18))
        cap = req["capture"]
        self.assertEqual((cap["duration_frames"], cap["duration_s"], cap["start"], cap["stop_exclusive"]),
                         (96, 4, 38, 56))
        self.assertEqual(cap["events"], [dict(name="click", frame=41)])
        self.assertIn("[38,56)", cap["prompt"])
        self.assertEqual(self.spec, original)
        self.asset("object")
        self.assertEqual(self.plan()["request"]["capture"]["duration_frames"], 192)
        self.shot["handles"] = [100, 100]
        self.assertFalse(self.plan()["ready"])
        del self.mode["reference_durations_s"], self.mode["durations_s"]
        self.assertEqual(self.plan()["request"]["capture"]["duration_frames"], 218)

    def test_pinned_edges_and_fractional_durations(self):
        self.shot["handles"] = [0, 0]
        self.mode["durations_s"] = [1.01, 4, 8]
        self.asset("first")
        self.assertEqual(self.plan()["request"]["capture"]["start"], 0)
        self.assertEqual(self.plan()["request"]["capture"]["duration_frames"], 96)
        self.shot["handles"] = [1, 0]
        self.assertFalse(self.plan()["ready"])
        self.shot["handles"] = [0, 0]
        self.asset("last")
        self.assertFalse(self.plan()["ready"])
        self.shot["refs"] = ["last"]
        self.assertEqual(self.plan()["request"]["capture"]["start"], 78)
        self.shot["handles"] = [0, 1]
        self.assertFalse(self.plan()["ready"])
        for bad in (True, None, [1, 2, 3], [0, False], [-1, 0], [2.5, 1], {"head": 3}):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "handles"):
                self.shot["handles"] = bad
                self.plan()

    def test_native_overlays_beats_and_review_live_on_the_right_clock(self):
        self.shot["handles"] = [1, 0]
        self.asset("overlay")
        self.shot["overlays"] = [dict(asset="overlay", frame=4, end_frame_exclusive=6, x=.1, y=.9)]
        self.board["shots"][0]["action"] = dict(
            attacker="red", defender="blue", camera="wide",
            beats={key:dict(frame=i+2, visible=key) for i,key in
                   enumerate(("anticipation", "contact", "reaction", "recovery"))})
        req = self.plan()["request"]
        cap = req["capture"]
        start = cap["start"]
        self.assertEqual(cap["overlays"][0], dict(self.shot["overlays"][0], frame=start+4,
                                                   end_frame_exclusive=start+6))
        self.assertEqual(req["overlays"][0]["frame"], 4)
        self.assertEqual(req["action"]["beats"][1]["output_frame"], 3)
        self.assertIn(dict(name="contact", frame=start+3, visible="contact", source="action.beats"), cap["events"])
        self.assertEqual(req["shot"]["action"]["beats"]["contact"]["frame"], 3)

    def test_observation_moves_source_without_changing_edit(self):
        self.shot["handles"] = [0, 0]
        self.board["shots"][0]["local_events"].append(dict(name="return", frame=12))
        self.save()
        path = self.root/"source.mp4"
        path.write_bytes(b"offline")
        job = prod.claim(self.root, self.name, "one")["job"]
        with patch.object(prod, "count_frames", return_value=96):
            for bad in ([("click", 1)], [("click", 92)], [("unknown", 15)],
                        [("click", 41), ("return", 55)], [("click", 41), ("click", 41)]):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    prod.accept(self.root, self.name, job, path.name, None, "bad", matches=bad)
            res = prod.accept(self.root, self.name, job, path.name, None, "observed",
                              matches=[("click", 41), ("return", 50)])
        self.assertEqual(res["media"]["start"], 38)
        self.assertEqual(res["media"]["stop_exclusive"], 56)
        prod.revise(self.root, self.name, job, "reviewed", matches=[("click", 47)])
        one, = prod.conform(self.root, self.name)["shots"]
        self.assertEqual((one["src_start_frame"], one["duration_frames"]), (44, 18))
        self.assertEqual(prod.plan(self.root, self.name)["attempts"], 1)
        self.mode["durations_s"] = [6, 8]
        self.save()
        self.assertFalse(prod.plan(self.root, self.name)["ready"])

    def test_slip_cannot_move_baked_overlay_or_unpadded_first_frame(self):
        from capture import trim
        self.mode["durations_s"].append(.75)
        self.asset("first")
        req = self.plan()["request"]
        with self.assertRaisesRegex(ValueError,"first"):
            trim(req,96,matches=[("click",47)])
        self.shot.update(refs=[],handles=[2,4])
        self.asset("overlay")
        self.shot["overlays"] = [dict(asset="overlay",frame=4,end_frame_exclusive=6,x=.5,y=.5)]
        req = self.plan()["request"]
        self.assertEqual(trim(req,96), (38,56))
        with self.assertRaisesRegex(ValueError,"post_layers"):
            trim(req,96,matches=[("click",47)])

    def test_old_ledger_cannot_reuse_a_trim_that_discards_a_pinned_edge(self):
        self.mode["durations_s"].append(.75)
        self.asset("first")
        self.save()
        path = self.root/"return.mp4"
        path.write_bytes(b"stub")
        job = prod.claim(self.root,self.name,"one")["job"]
        with patch.object(prod,"count_frames",return_value=48):
            accepted = prod.accept(self.root,self.name,job,path.name,0,"marker")
        old = dict(accepted["media"],start=5,stop_exclusive=23)
        with prod.ledger(self.root,write=True) as db:
            db.execute("UPDATE jobs SET media=? WHERE id=?", (json.dumps(old),job))
        self.assertEqual(prod.plan(self.root,self.name)["shots"][0]["status"],"retrim")
        with self.assertRaisesRegex(ValueError,"incomplete"):
            prod.conform(self.root,self.name)
        prod.revise(self.root,self.name,job,"restore start",start=0)
        self.assertEqual(prod.conform(self.root,self.name)["shots"][0]["src_start_frame"],0)
        self.assertEqual(prod.plan(self.root,self.name)["attempts"],1)

    def test_approved_edges_and_ambiguous_marks_cannot_be_slipped(self):
        self.shot["handles"] = [0, 0]
        self.asset("first")
        self.board["shots"][0]["local_events"].append(dict(name="click", frame=4))
        self.save()
        (self.root/"roll.mp4").write_bytes(b"stub")
        job = prod.claim(self.root, self.name, "one")["job"]
        with patch.object(prod, "count_frames", return_value=96):
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                prod.accept(self.root, self.name, job, "roll.mp4", None, "ambiguous", matches=[("click", 3)])
            with self.assertRaisesRegex(ValueError, "first"):
                prod.accept(self.root, self.name, job, "roll.mp4", 1, "shifted")
            prod.accept(self.root, self.name, job, "roll.mp4", None, "observed")
        with self.assertRaisesRegex(ValueError, "first"):
            prod.revise(self.root, self.name, job, "trim", start=1)


if __name__ == "__main__":
    unittest.main()
