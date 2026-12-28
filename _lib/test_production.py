"""Exercise the local queue, including concurrent Studio processes, without codecs."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import action_select
import production as prod
from production_spec import from_edit
import studio


class Queue(unittest.TestCase):
    name = "production.json"

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="制作 "))).resolve()
        self.board = dict(project_id="demo", fps=24, aspect_ratio="16:9",
                          shots=[dict(shot_id=s, duration_s=1, subject_action=s) for s in "abc"])
        self.spec = dict(board="board.json", shots={s:dict(backend="local") for s in "abc"},
                         backends={"local":dict(revision="1", fps=[24], aspects=["16:9"],
                                   controls=["character","camera","seed","motion"])})
        self.save()

    def save(self):
        (self.root/"board.json").write_text(json.dumps(self.board))
        (self.root/self.name).write_text(json.dumps(self.spec))

    def status(self):
        return [s["status"] for s in prod.plan(self.root)["shots"]]

    def claim(self, sid="a"):
        return prod.claim(self.root, self.name, sid)["job"]

    def attach(self, sid, job=None, start=0, total=60):
        file = sid + ".mp4"
        (self.root/file).write_bytes(sid.encode())
        job = job or self.claim(sid)
        with patch.object(prod, "count_frames", return_value=total):
            prod.accept(self.root, self.name, job, "./"+file, start, "marker")
        return job

    def test_simultaneous_cli_claims_and_recovery(self):
        self.assertEqual(self.status(), ["ready"]*3)
        self.assertFalse((self.root/".production").exists())
        args = [sys.executable, studio.__file__, str(self.root), "production"]
        jobs = [subprocess.Popen(args+["claim","b"], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE) for _ in range(2)]
        results = [j.communicate(timeout=15) for j in jobs]
        self.assertEqual(sorted(j.returncode for j in jobs), [0,2], results)
        self.assertIn(b"active", b"".join(err for _,err in results))
        request = json.loads(next(out for out,_ in results if out))
        previous, = json.loads(subprocess.check_output(args+["history"]))
        self.assertEqual(request["request"], previous["request"])
        prod.fail(self.root, request["job"], "transport", "confirmed not delivered")
        new = self.claim("b")
        self.assertNotEqual(request["job"], new)
        with self.assertRaisesRegex(ValueError, "closed"):
            self.attach("b", request["job"])
        self.attach("b", new)

    def test_directional_failure_repair_and_limits(self):
        self.spec["limits"] = dict(total=3, per_shot=2)
        self.save()
        prod.fail(self.root, self.claim(), "identity", "missing badge")
        self.spec["shots"]["a"].update(controls=dict(seed=72, camera="close"), prompt="different")
        self.save()
        self.assertEqual(self.status()[0], "revise")
        with self.assertRaisesRegex(ValueError, "revise"):
            self.claim()
        self.spec["assets"] = dict(ref=dict(file="ref", role="character"))
        self.spec["shots"]["a"]["refs"] = ["ref"]
        (self.root/"ref").write_bytes(b"r")
        self.save()
        prod.fail(self.root, self.claim(), "transport", "cancelled")
        self.assertEqual(self.status(), ["limit","ready","ready"])
        self.claim("b")
        self.assertEqual(self.status(), ["limit","active","limit"])

    def test_cosmetic_changes_cannot_reopen_a_take(self):
        (self.root/"guide").write_bytes(b"guide")
        self.spec["assets"] = dict(ref=dict(role="character",file="guide"))
        self.spec["shots"]["a"].update(refs=["ref"],prompt="go forward")
        self.save()
        self.attach("a")
        self.spec["assets"]["ref"]["file"] = "./guide"
        self.spec["shots"]["a"].update(controls=dict(seed=99),prompt="go  forward")
        self.save()
        self.assertEqual(self.status()[0],"reuse")
        (self.root/"guide").write_bytes(b"edited")
        self.assertEqual(self.status()[0],"ready")

    def test_repair_keys_cannot_be_reset_by_random_draw(self):
        for sid, reason in zip("abc", ("content","motion","framing")):
            prod.fail(self.root, self.claim(sid), reason, "bad fit")
            self.spec["shots"][sid]["controls"] = dict(seed=23)
        self.save()
        self.assertEqual(self.status(), ["revise"]*3)
        self.spec["shots"]["a"].update(prompt="corrected")
        self.spec["shots"]["b"].update(controls=dict(motion="hold"))
        self.spec["shots"]["c"].update(controls=dict(camera="wide"))
        self.save()
        self.assertEqual(self.status(), ["ready"]*3)

    def test_short_file_stale_job_and_corrupt_source(self):
        job = self.claim()
        with self.assertRaisesRegex(ValueError, "short"):
            self.attach("a", job, 1, 24)
        self.board["shots"][0]["duration_s"] = 2
        self.save()
        self.assertEqual(self.status()[0], "superseded")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.attach("a", job)
        prod.fail(self.root, job, "transport", "old version discarded")
        active = self.attach("a")
        (self.root/"a.mp4").write_bytes(b"changed")
        self.assertEqual(self.status()[0], "restore")
        (self.root/"a.mp4").write_bytes(b"a")
        self.assertEqual(self.status()[0], "reuse")
        prod.revise(self.root, self.name, active, "early", reason="timing")
        self.assertEqual(self.status()[0], "revise")

    def test_dependencies_propagate_cuts_but_not_absolute_offsets(self):
        self.spec["depends_on"] = dict(b=["a"])
        self.save()
        self.assertEqual(self.status(), ["ready","blocked","ready"])
        first = self.attach("a")
        self.attach("b")
        self.attach("c")
        prod.revise(self.root, self.name, first, "match motion", start=1)
        self.assertEqual(self.status(), ["reuse","ready","reuse"])
        prod.revise(self.root, self.name, first, "reset", start=0)
        self.assertEqual(self.status(), ["reuse"]*3)
        self.board["shots"][0]["duration_s"] = 2
        self.save()
        self.assertEqual(self.status(), ["ready","blocked","reuse"])
        self.attach("a")
        self.assertEqual(self.status(), ["reuse","ready","reuse"])
        self.assertEqual(prod.plan(self.root)["shots"][1]["request"]["upstream"]["a"]["stop_exclusive"],48)

    def test_no_drop_of_action_contract_and_cumulative_rounding(self):
        for shot in self.board["shots"]:
            shot["duration_s"] = 1.1
        self.save()
        for s in "abc":
            self.attach(s)
        bound = prod.conform(self.root, self.name)
        self.assertEqual([s["duration_frames"] for s in bound["shots"]], [26,27,26])
        self.board["shots"][0].update(t0=1, t1=2.1)
        self.save()
        with self.assertRaisesRegex(ValueError,"zero"):
            prod.plan(self.root)
        for key in ("video_model","action","keyframe_ref","src_clip_id"):
            with self.assertRaisesRegex(ValueError, "board"):
                from_edit(dict(shots=[{key:{}}]), "9:16","demo")

    def test_no_fake_action_review_and_retrim_after_annotation(self):
        self.board["shots"][0]["action"] = dict(attacker="one", defender="two", camera="wide",
            beats={name:dict(frame=4+i, visible=name) for i,name in
                   enumerate(("anticipation","contact","reaction","recovery"))})
        self.save()
        job = self.attach("a")
        self.attach("b")
        self.attach("c")
        with self.assertRaisesRegex(ValueError, "action-form"):
            prod.conform(self.root, self.name)
        form = prod.action_form(self.root, self.name)
        row, = form["takes"]
        self.assertIsNone(row["beats"]["contact"])
        row.update(reviewer="fixture",note="measured",readability=4,
                   beats=dict(anticipation=5,contact=6,reaction=7,recovery=8))
        (self.root/"review.json").write_text(json.dumps(form))
        with patch.object(action_select.media, "count_frames", return_value=60):
            with self.assertRaisesRegex(ValueError,"--start 1"):
                prod.conform(self.root, self.name, "review.json")
            prod.revise(self.root,self.name,job,"shift",start=1)
            bound = prod.conform(self.root, self.name, "review.json")
            self.assertEqual(bound["shots"][0]["src_start_frame"],1)

    def test_post_edit_reuses_picture_and_missing_layer_blocks_only_conform(self):
        for s in "abc":
            self.attach(s)
        self.spec.update(assets=dict(key=dict(role="overlay",file="layer")),
                         post_layers=dict(a=[dict(asset="key", frame=1, end_frame_exclusive=3)]))
        self.save()
        self.assertEqual(self.status(), ["reuse"]*3)
        with self.assertRaisesRegex(ValueError,"missing post"):
            prod.conform(self.root, self.name)
        (self.root/"layer").write_bytes(b"layer")
        bound = prod.conform(self.root, self.name)
        self.spec["post_layers"]["a"][0]["x"] = .65
        self.save()
        self.assertNotEqual(bound, prod.conform(self.root, self.name))
        self.assertEqual(prod.plan(self.root)["attempts"],3)

    def test_studio_opt_in_blocks_stale_even_when_forced(self):
        ep = dict(id="demo", width=160, height=90, fps=24, design_mode="blank",
                  production=dict(picture="public/base.mp4"))
        studio.write_json(self.root/"episode.json",ep)
        self.assertEqual(studio.cmd_status(self.root)["next"]["stage"],"production")
        with self.assertRaisesRegex(ValueError,"production plan"):
            studio.cmd_render(self.root,force=True)

    def test_cross_timeline_import_does_not_tie_dialogue_to_picture(self):
        repo = Path(__file__).resolve().parents[1]
        for path in ["010-whiteboard-euler/src/timeline.json","b-vibe/b006-on-the-way/timeline_plan_v2.json"]:
            doc = json.loads((repo/path).read_bytes())
            board = from_edit(doc, "16:9","demo")
            self.assertGreater(len(board["shots"]),1)
            (doc.get("dialogue") or doc.get("cues"))[0]["text"] = "retake"
            self.assertEqual(board, from_edit(doc, "16:9","demo"))
        self.spec.pop("board")
        self.spec.update(timeline="board.json",project_id="demo",aspect_ratio="16:9")
        self.board = dict(fps=24,durationSec=3,
                          segments=[dict(id=s,t=i,label=s) for i,s in enumerate("abc")],
                          events={"on":1.25})
        self.save()
        self.assertEqual(prod.plan(self.root)["shots"][1]["request"]["shot"]["local_events"],
                         [dict(name="on",frame=6)])

    def test_partial_errors_and_malformed_graph(self):
        self.board["shots"][1].pop("subject_action")
        self.save()
        self.assertEqual(self.status(), ["ready","blocked","ready"])
        for deps in (dict(a=["unknown"]),dict(a=["b"],b=["a"]),dict(a=["b","b"])):
            self.spec["depends_on"] = deps
            self.save()
            with self.assertRaises(ValueError):
                self.claim()
        (self.root/self.name).write_text('{"a":1,"a":2}')
        with self.assertRaisesRegex(ValueError,"duplicate"):
            prod.plan(self.root)


if __name__ == "__main__":
    unittest.main()
