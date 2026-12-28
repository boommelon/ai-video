"""Offline plan compilation. Fixtures are opaque bytes, not generated media."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import generation_plan as gp
else:
    import generation_plan as gp


class Planning(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.board = dict(project_id="local", fps=24, aspect_ratio="9:16",
                          shots=[dict(shot_id=s, duration_s=4, subject_action=s) for s in "abc"])
        self.profile = dict(revision="1", fps=[24], aspects=["9:16"], durations_s=[4,8],
                            controls=["character","environment","camera","motion","first","last","overlay"])
        self.spec = dict(backends={"manual": self.profile}, assets={},
                         shots={s: dict(backend="manual") for s in "abc"})
        self.shots = self.spec["shots"]
        self.add("hero", "character", "hero")
        self.add("place", "environment")
        self.shots["a"].update(refs=["hero","place"], controls={"camera":"fixed", "motion":"walk"})
        self.shots["c"].update(refs=["hero"])

    def add(self, key, role, identity=None):
        path = f"原始 {key}.bin"
        asset = dict(file=path, role=role)
        if identity:
            asset["identity"] = identity
        self.spec["assets"][key] = asset
        (self.root / path).write_bytes(key.encode())
        return self.root / path

    def plan(self):
        return gp.compile_plan(self.board, self.spec, self.root)

    def test_reuse_and_selective_invalidation(self):
        source = deepcopy(self.spec)
        with patch.object(gp, "digest", wraps=gp.digest) as digest:
            first = self.plan()
            self.assertEqual(digest.call_count,2)
        self.assertTrue(first["ready"])
        self.assertEqual(first, self.plan())
        self.assertEqual(self.spec, source)
        self.assertEqual(first["shots"][2]["request"]["start_frame"],192)
        (self.root / "原始 hero.bin").write_bytes(b"change")
        second = self.plan()
        self.assertEqual([a["recipe_id"] == b["recipe_id"] for a,b in zip(first["shots"],second["shots"])],
                         [False,True,False])
        self.profile["revision"] = "2"
        self.assertNotEqual(second["shots"][1]["recipe_id"], self.plan()["shots"][1]["recipe_id"])

    def test_identity_returns_after_cutaway_and_pin(self):
        self.add("other", "character", "hero")
        self.shots["c"]["refs"] = ["other"]
        self.assertIn("身份", self.plan()["shots"][2]["issues"][0])
        self.spec["assets"]["hero"]["sha256"]="0"*64
        self.assertIn("摘要", self.plan()["shots"][0]["issues"][0])

    def test_missing_empty_unknown_escape(self):
        self.add("empty","first").write_bytes(b"")
        self.shots["a"]["refs"] += ["empty","missing"]
        self.board["shots"][0]["keyframe_ref"]="../outside.jpg"
        result = self.plan()
        self.assertFalse(result["ready"])
        for item in ("empty","missing","outside"):
            self.assertIn(item, str(result["shots"][0]["issues"]))

    def test_mode_limits_duration_and_incompatibilities(self):
        self.profile.update(reference_durations_s=[8], conflicts=[["camera","motion"]],
                            max_refs=1, limits={"character":0}, required=["first"])
        msg = str(self.plan()["shots"][0]["issues"])
        for item in ("8 秒","不能同时","上限","first","character"):
            self.assertIn(item, msg)
        self.board["shots"][0]["duration_s"]=17
        self.assertIn("至少 3 镜",str(self.plan()["issues"]))

    def test_missing_backend_or_incorrect_constraints(self):
        self.profile.update(model="other",fps=[30],aspects=["16:9"])
        self.board["shots"][0]["video_model"]="procedural"
        self.shots["a"]["controls"]["depth"]="mask"
        del self.shots["b"]
        msg = str(self.plan()["issues"])
        for item in ("video_model","fps","aspect_ratio","depth","未登记后端"):
            self.assertIn(item, msg)

    def test_overlay_local_clock_and_no_silent_fallback(self):
        self.add("clock","overlay")
        layer = dict(asset="clock",frame=95,end_frame_exclusive=96,x=.5,y=.25)
        self.shots["c"]["overlays"]=[layer]
        request = self.plan()["shots"][2]["request"]
        self.assertEqual(request["overlays"],[layer])
        self.assertEqual(request["references"][-1]["id"],"clock")
        self.assertTrue(self.plan()["ready"])
        layer["frame"]=True
        layer["x"]=2
        self.profile["controls"].remove("overlay")
        issues=str(self.plan()["issues"])
        for item in ("越界","归一化","不支持 overlay"):
            self.assertIn(item,issues)

    def test_procedural_and_cumulative_rounding(self):
        self.add("module","source")
        self.spec["backends"]["canvas"]=dict(revision="r",controls=["source"],required=["source"],
                                               fps=[24],aspects=["9:16"])
        for shot in self.board["shots"]:
            shot["duration_s"]=.1
            self.shots[shot["shot_id"]]=dict(backend="canvas",refs=["module"])
        result=self.plan()
        self.assertTrue(result["ready"])
        self.assertEqual([s["request"]["duration_frames"] for s in result["shots"]],[2,3,2])

    def test_structured_action_and_legacy_named_assets(self):
        self.board["shots"] = self.board["shots"][:1]
        shot = self.board["shots"][0]
        shot["action"]=dict(attacker="one",defender="two",camera="wide",references={"move":"rehearsal"},
                            beats={name:dict(frame=i+4,visible=name) for i,name in enumerate(
                                ("anticipation","contact","reaction","recovery"))})
        self.spec["shots"]={"a":self.shots["a"]}
        self.assertFalse(self.plan()["ready"])
        self.add("rehearsal","motion")
        result=self.plan()
        self.assertTrue(result["ready"])
        self.assertEqual(result["shots"][0]["request"]["action"]["beats"][1]["output_frame"],5)

    def test_invalid_documents(self):
        for bad in (dict(fps=[True]),dict(limits={"first":-1}),dict(required=["bogus"]),
                    dict(contrlos=[]),dict(durations_s=[float("nan")])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gp.compile_plan(self.board,dict(self.spec,backends={"manual":dict(self.profile,**bad)}),self.root)
        self.board["shots"][0]["src_clip_duration_s"]=1
        with self.assertRaisesRegex(ValueError,"SLOW-MO"):
            self.plan()


if __name__ == "__main__":
    unittest.main()
