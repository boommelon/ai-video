"""One multi-shot request with per-shot re-use, time budgets and observed cut points."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import production as prod
from vibe_preview import read, encoded

ROOT = Path(__file__).resolve().parents[1]


class Roll(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="一次回片 "))).resolve()
        self.name = "production.json"
        self.ids = ["S01","S02","S03"]
        self.mode = dict(revision="example",controls=["motion","object","first","last","camera","overlay"],
                         fps=[24],aspects=["16:9","9:16"],durations_s=[4,6,8],max_shots=3)
        self.spec = dict(backends=dict(stub=self.mode), board="board.json",
                         shots={k:dict(backend="stub",handles=[0,0]) for k in self.ids})
        self.board = dict(project_id="markers",fps=24,aspect_ratio="16:9",
                          shots=[dict(shot_id=k,duration_s=1,subject_action=k,
                                      local_events=[dict(name="click",frame=6)]) for k in self.ids])
        (self.root/"board.json").write_bytes(encoded(self.board))
        (self.root/"returned.mp4").write_bytes(b"original")
        (self.root/"other.mp4").write_bytes(b"other")
        self.save()

    def cli(self, *args):
        cmd = [sys.executable, ROOT/"_lib/studio.py", self.root, *args]
        proc = subprocess.run(cmd,capture_output=True)
        self.assertEqual(proc.returncode,0,proc.stderr)
        return json.loads(proc.stdout)

    def save(self):
        (self.root/self.name).write_bytes(encoded(self.spec))

    def plan(self, **kw):
        return prod.roll(self.root, self.name, self.ids, **kw)

    def test_atomic_reservation_explicit_acceptance_and_local_repair(self):
        estimate = self.plan()
        self.assertFalse((self.root/".production").exists())
        self.assertEqual([s["start"] for s in estimate["request"]["shots"]],[12,36,60])
        self.assertEqual([s["events"][0]["frame"] for s in estimate["request"]["shots"]],[18,42,66])
        self.assertEqual((estimate["separate_frames"],estimate["grouped_frames"]),(288,96))
        self.mode["revision"] = "two"
        self.save()
        with self.assertRaisesRegex(ValueError,"changed"):
            self.plan(reserve=True,expect=estimate["plan_sha256"])
        self.assertEqual(prod.plan(self.root)["attempts"],0)
        tickets = self.plan(reserve=True)
        with self.assertRaisesRegex(ValueError,"active"):
            self.plan(reserve=True)
        first,middle,last = tickets["jobs"].values()
        with prod.ledger(self.root) as db:
            log = prod.history(db)
        self.assertEqual(json.loads(log[-1]["request"])["roll"]["packet"],tickets["request"])
        with patch.object(prod, "count_frames",return_value=96):
            def accept(job, frame, file="returned.mp4"):
                return prod.accept(self.root,self.name,job,file,None,"calibration",
                                   matches=[("click",frame)] if frame is not None else [])
            with self.assertRaisesRegex(ValueError,"confirm"):
                accept(middle,None)
            accept(middle,43)
            with self.assertRaisesRegex(ValueError,"overlapping"):
                accept(first,20)
            with self.assertRaisesRegex(ValueError,"same returned"):
                accept(last,67,"other.mp4")
            accept(first,19)
            accept(last,67)
        selected = prod.conform(self.root,self.name)
        self.assertEqual([s["src_start_frame"] for s in selected["shots"]],[13,37,61])
        with self.assertRaisesRegex(ValueError,"overlapping"):
            prod.revise(self.root,self.name,middle,"slip",start=36)
        self.spec["shots"]["S02"]["prompt"] = "show hand"
        self.save()
        plan = prod.plan(self.root)
        self.assertEqual([r["status"] for r in plan["shots"]],["reuse","ready","reuse"])
        self.assertEqual(plan["attempts"],3)

    def test_active_snapshot_and_group_wide_invalidation(self):
        tickets = self.plan(reserve=True)
        current = prod.plan(self.root,self.name)["shots"]
        self.assertEqual([s["request"]["capture"]["start"] for s in current],[12,36,60])
        self.assertTrue(all("roll" in s["request"] for s in current))
        self.spec["shots"]["S01"]["handles"] = [8,8]
        self.save()
        after = prod.plan(self.root,self.name)["shots"]
        self.assertEqual([s["status"] for s in after], ["superseded"]*3)
        with patch.object(prod,"count_frames",return_value=96), self.assertRaisesRegex(ValueError,"changed"):
            prod.accept(self.root,self.name,tickets["jobs"]["S02"],"returned.mp4",36,"late")

    def test_bad_middle_does_not_revoke_unrelated_parts_of_the_same_return(self):
        tickets = self.plan(reserve=True)
        left, middle, right = tickets["jobs"].values()
        prod.fail(self.root, middle, "motion", "bad motion")
        self.assertEqual([r["status"] for r in prod.plan(self.root,self.name)["shots"]],
                         ["active","revise","active"])
        with patch.object(prod,"count_frames",return_value=96):
            prod.accept(self.root,self.name,left,"returned.mp4",12,"first")
            prod.accept(self.root,self.name,right,"returned.mp4",60,"last")
        self.assertEqual([r["status"] for r in prod.plan(self.root,self.name)["shots"]],
                         ["reuse","revise","reuse"])

    def test_structured_action_review_accepts_only_locked_windows_of_one_roll(self):
        from action_board import PHASES
        import action_select
        for shot in self.board["shots"]:
            shot["action"] = dict(attacker="orange",defender="jade",camera="wide",
                                  beats={p:dict(frame=i*3,visible=p) for i,p in enumerate(PHASES,1)})
        (self.root/"board.json").write_bytes(encoded(self.board))
        tickets = self.plan(reserve=True)
        with patch.object(prod,"count_frames",return_value=96):
            for job,start in zip(tickets["jobs"].values(),[12,36,60]):
                prod.accept(self.root,self.name,job,"returned.mp4",start,"observed")
        form = prod.action_form(self.root,self.name)
        for item,start in zip(form["takes"],[12,36,60]):
            item.update(readability=4,reviewer="calibration",note="contact marker",
                        beats={p:start+i*3 for i,p in enumerate(PHASES,1)})
            for key, frame in (("entry",start),("exit",start+23)):
                if key in item:
                    item[key].update(frame=frame,state={"接续姿势":"aligned"})
        path = self.root/"review.json"
        path.write_bytes(encoded(form))
        with patch.object(action_select.media,"count_frames",return_value=96):
            bound = prod.conform(self.root,self.name,path.name)
            self.assertEqual([s["src_start_frame"] for s in bound["shots"]],[12,36,60])
            item = form["takes"][1]
            item["beats"]["contact"] += 1
            item["entry"]["frame"] += 1
            item["exit"]["frame"] += 1
            path.write_bytes(encoded(form))
            with self.assertRaisesRegex(ValueError,"reviewed roll window"):
                prod.conform(self.root,self.name,path.name)

    def test_roll_uses_reference_mode_and_combined_capability_limits(self):
        for k,s in self.spec["shots"].items():
            (self.root/k).write_bytes(k.encode())
            s["refs"] = [k]
        self.spec["assets"] = {k:dict(role="object",file=k) for k in self.ids}
        self.mode.update(max_refs=2,reference_durations_s=[8])
        self.save()
        with self.assertRaisesRegex(ValueError,"上限"):
            self.plan()
        self.mode["max_refs"] = 3
        self.save()
        self.assertEqual(self.plan()["grouped_frames"],192)
        self.spec["assets"]["S02"]["role"]="first"
        self.save()
        with self.assertRaisesRegex(ValueError,"inside a roll"):
            self.plan()

    def test_short_capability_and_wrong_order_never_reserve_part_of_a_group(self):
        self.spec["limits"]=dict(total=2)
        self.save()
        with self.assertRaisesRegex(ValueError,"remaining"):
            self.plan(reserve=True)
        for ids in (self.ids[::-1],self.ids[::2],self.ids[:1],["S01","S01"]):
            with self.assertRaisesRegex(ValueError,"consecutive"):
                prod.roll(self.root,self.name,ids,reserve=True)
        self.mode["max_shots"]=1
        self.save()
        with self.assertRaisesRegex(ValueError,"max_shots"):
            self.plan(reserve=True)
        self.assertEqual(prod.plan(self.root)["attempts"],0)

    def test_pinned_edges_distribute_only_internal_slack(self):
        self.spec["assets"] = dict(first=dict(file="board.json",role="first"),
                                   last=dict(file="other.mp4",role="last"))
        self.spec["shots"]["S01"]["refs"] = ["first"]
        self.spec["shots"]["S03"]["refs"] = ["last"]
        self.save()
        rows = self.plan()["request"]["shots"]
        self.assertEqual([(s["start"],s["stop_exclusive"]) for s in rows],
                         [(0,24),(36,60),(72,96)])

    def test_original_rehearsals_to_cli_in_both_formats(self):
        for scene, words in (("parry","exchange"),("feint","feint"),("handoff","handoff")):
            for name in (scene+".json",words+"-brief.json"):
                shutil.copyfile(ROOT/"docs/staging"/name,self.root/name)
            for w,h in ((640,360),(360,640)):
                folder = scene+str(w)
                self.cli("stage",scene+".json","--brief",words+"-brief.json",
                         "--drawings","40","--guides","--size",str(w),str(h),"--out",folder)
                specfile = folder+"/production.json"
                cli = ["production","--spec",specfile]
                self.cli(*cli,"init","--board",folder+"/shotlist.json","--guides",folder+"/guides.json",
                         "--handles","0","0")
                spec = read(self.root/specfile)
                spec["backends"]["stub"]=self.mode
                for shot in spec["shots"].values():
                    shot["backend"]="stub"
                (self.root/specfile).write_bytes(encoded(spec))
                out = self.cli(*cli,"roll",*self.ids)
                self.assertEqual((out["separate_frames"],out["grouped_frames"]),(288,96))
                request = out["request"]
                self.assertEqual(len(request["references"]),3)
                board = read(self.root/spec["board"])
                for part, shot in zip(request["shots"],board["shots"],strict=True):
                    self.assertEqual(part["start"],shot["start_frame"]+12)
                    self.assertEqual(part["stop_exclusive"],shot["end_frame"]+12)
                    for e in part["events"]:
                        self.assertEqual(e["frame"],round(board["events"][e["name"]]*24)+12)


if __name__ == "__main__":
    unittest.main()
