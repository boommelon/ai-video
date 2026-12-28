"""Public commands on original calibration scenes, no accounts or external media."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from stage_bundle import compile_stage, StagePlanError
from stage_cli import inspect_return

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT/"docs/staging"


class StageTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.project = Path(tmp) / "中文 project"
        self.project.mkdir()
        for path in EXAMPLES.glob("*.json"):
            (self.project/path.name).write_bytes(path.read_bytes())

    def run_cli(self, *args, ok=True, encoding="utf-8"):
        result = subprocess.run([sys.executable, ROOT/"_lib/studio.py", self.project, *args],
                                cwd=self.project, capture_output=True,
                                env=dict(os.environ,PYTHONIOENCODING=encoding))
        self.assertEqual(result.returncode == 0, ok, result.stderr.decode(encoding, "replace"))
        if ok:
            return json.loads(result.stdout.decode(encoding))
        return result.stderr.decode(encoding, "replace")

    def test_full_workflow_in_both_formats(self):
        for name, brief in [("parry", "exchange"), ("feint", "feint"), ("handoff", "handoff")]:
            for w,h in [(640,360),(360,640)]:
                folder = self.project / f"{name}-{w}"
                cmd = ("stage", name+".json", "--brief", brief+"-brief.json", "--drawings", "40",
                       "--size", str(w), str(h), "--out", folder.name)
                result = self.run_cli(*cmd, encoding="ascii")
                self.assertFalse(result["limits"])
                self.assertEqual(result["drawings"], 40)
                self.assertTrue((folder/"stage.html").is_file())
                bundle = json.loads((folder/"bundle.json").read_bytes())
                self.assertEqual(bundle["report"]["drawings"],40)
                self.assertEqual(len(list((folder/"pose").glob("*.json"))), 72)
                for f in bundle["report"]["pins"]:
                    self.assertEqual(bundle["exposure"][f], f)
                plan = json.loads((folder/"shotlist.json").read_bytes())
                self.assertEqual(plan["audio_plan"]["boundaries_frames"],
                                 [0]+[s["end"] for s in result["shots"]])
                self.assertEqual(sum(s["duration_frames"] for s in plan["shots"]),72)
                self.assertEqual(len(bundle["directions"]),3)
                if name == "parry":
                    self.assertEqual(result["minimum_drawings"],38)
                    self.assertEqual([x["frame"] for x in result["foley"]],[16,49])
                    self.assertEqual(result["witness"]["hits"][0]["frame"],32)
                    self.assertEqual(result["witness"]["hits"][0]["leave"],34)
                    self.assertLess(bundle["frames"][52]["jade.LWrist"][0],-.11)
                    self.assertGreater(bundle["frames"][52]["jade.LWrist"][0],
                                       bundle["frames"][52]["ember.RWrist"][0])
                if name == "feint":
                    for f in (17,29,42,58,68):
                        self.assertEqual(bundle["exposure"][f],f)
                if name == "handoff":
                    self.assertIn("prop.keepsake",bundle["before"][31])
                self.assertIn("already exists",self.run_cli(*cmd,ok=False))

    def test_directions_work_without_renderer(self):
        self.run_cli("direct","exchange-brief.json","--out","text")
        folder = self.project/"text"
        trial = json.loads((folder/"trial.json").read_bytes())["trials"][0]
        for mode in ("open","guided"):
            actual = hashlib.sha256((folder/(mode+".txt")).read_bytes()).hexdigest()
            self.assertEqual(trial[mode]["prompt_sha256"], actual)
        result = self.run_cli("take-study", "text/trial.json")
        self.assertEqual(result["excluded"], ["pair-1"])
        self.assertFalse(result["notes"])

    def test_crossing_out_of_frame_or_hidden_by_cut_is_not_a_solution(self):
        scene = json.loads((EXAMPLES/"parry.json").read_bytes())
        scene["cameras"]["low"] = dict(eye=[0,1.04,2.6], look=[0,1.04,0],fov=22)
        scene["directing"]["shots"][-1]["cameras"] = ["low"]
        scene["directing"]["focus"] = ["ember.RWrist","jade.LWrist","ember.Hip","jade.Hip"]
        with self.assertRaises(StagePlanError) as exc:
            compile_stage(scene,640,360)
        self.assertTrue(any("prop." in r["reason"] for r in exc.exception.report["rejected"]))
        scene["cameras"]["rear"] = dict(eye=[0,1.28,-3.8],look=[0,.9,0],fov=32)
        scene["directing"]["shots"] = [dict(end=59,cameras=["wide"]),dict(end=72,cameras=["rear"])]
        with self.assertRaisesRegex(StagePlanError,"cut inside beat"):
            compile_stage(scene,640,360)

    def test_head_reactions_are_not_inside_their_own_torso(self):
        for name in ["parry","feint","handoff"]:
            scene = json.loads((EXAMPLES/(name+".json")).read_bytes())
            scene["directing"]["beats"].append(dict(frame=3,points=scene["directing"]["focus"][:1]))
            self.assertIn(3,compile_stage(scene,640,360)["report"]["pins"])

    def test_stage_fails_cleanly(self):
        args = ("stage","parry.json","--out","broken")
        self.assertIn("38 drawings",self.run_cli(*args,"--drawings","36",ok=False))
        self.assertIn("brief shot",self.run_cli(*args,"--brief","handoff-brief.json",ok=False))
        self.assertIn("outside",self.run_cli(*args,"--stills","72",ok=False))
        self.assertFalse((self.project/"broken").exists())

    def test_rejected_early_visual_contact_and_visible_miss(self):
        scene = json.loads((EXAMPLES/"parry.json").read_bytes())
        scene["directing"]["bodies"] = []
        scene["directing"]["shots"][0]["cameras"] = ["blocked","wide"]
        report = compile_stage(scene,640,360)["report"]
        self.assertTrue(any(x["frame"] == 15 and x["name"]=="blocked" and
                            "clearance" in x["reason"] for x in report["rejected"]))

    def test_return_inspection_never_borrows_the_planned_wrist(self):
        self.run_cli("stage","parry.json","--out","plan")
        file = self.project/"plan/bundle.json"
        b=json.loads(file.read_bytes())
        for person in b["poses"][16]["people"]:
            person["pose_keypoints_2d"][12:15] = [0,0,0]
        (self.project/"seen.json").write_text(json.dumps(b), encoding="utf-8")
        self.run_cli("pose-diff","plan/bundle.json","seen.json","--out","qc")
        self.assertTrue((self.project/"qc/review.html").is_file())
        diff=json.loads((self.project/"qc/diff.json").read_bytes())
        self.assertEqual(diff["shots"][0]["result"]["events"][0]["original"]["unknown"],"observed_a")

    def test_actor_ids_survive_json_sorting_and_legacy_import(self):
        from test_stage_bundle import rehearsal
        bundle = compile_stage(rehearsal(),640,480)
        expected = inspect_return(bundle,bundle,3)
        sorted_copy = json.loads(json.dumps(bundle,sort_keys=True))
        self.assertEqual(inspect_return(sorted_copy,bundle,3), expected)
        bundle.pop("actor_order")
        self.assertEqual(inspect_return(bundle,bundle,3), expected)
        for order in (["zinc","zinc"], ["ash"], ["ash","other"]):
            with self.assertRaisesRegex(ValueError, "actor_order"):
                inspect_return(dict(bundle,actor_order=order),bundle,3)

    def test_return_cannot_silently_skip_shots_or_events(self):
        import copy
        b = compile_stage(json.loads((EXAMPLES/"parry.json").read_bytes()),640,360)
        for field,value in (("shots",b["shots"][:-1]), ("shots",b["shots"][1:]),
                            ("shots",b["shots"]*2), ("events",[dict(b["events"][0],start=72)])):
            with self.assertRaises(ValueError):
                inspect_return({**b,field:value},b,3)
        bad = copy.deepcopy(b)
        bad["poses"][16]["people"].reverse()
        with self.assertRaisesRegex(ValueError,"person_id"):
            inspect_return(bad,b,3)

    def test_shot_local_association_and_fps(self):
        b = compile_stage(json.loads((EXAMPLES/"parry.json").read_bytes()),640,360)
        ref = dict(width=640,height=360,fps=24.,poses=json.loads(json.dumps(b["poses"])))
        for p in ref["poses"]:
            p["people"].reverse()
        ref["poses"][32]["people"] = []
        report = inspect_return(b,ref,3)
        first, middle, last = report["shots"]
        self.assertEqual(first["result"]["frames"][16]["mapping"],[1,0])
        self.assertIsNotNone(middle["result"]["events"][0]["original"]["unknown"])
        self.assertEqual(last["start"],44)
        self.assertEqual(last["result"]["events"][0]["original"]["frame"],5)
        for change in [dict(fps=25.),dict(width=641),dict(poses=ref["poses"][:-1])]:
            with self.assertRaisesRegex(ValueError,"same framing"):
                inspect_return(b,ref|change,3)


if __name__ == "__main__":
    unittest.main()
