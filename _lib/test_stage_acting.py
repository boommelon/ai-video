"""Event-bound performance, using the public calibration scenes and local exports."""
import argparse
from copy import deepcopy
import json
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import stage_cli, stage_pose
    from .stage_bundle import StagePlanError, compile_stage
    from .test_stage_bundle import rehearsal
else:
    import stage_cli, stage_pose
    from stage_bundle import StagePlanError, compile_stage
    from test_stage_bundle import rehearsal


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "docs/staging/acting"


def variation(choice):
    edit = json.loads((EXAMPLES / (choice+".json")).read_bytes())
    return dict(json.loads((ROOT / edit["base"]).read_bytes()), acting=edit["acting"])


def relative(row, name, joint):
    return tuple(x-y for x, y in zip(row[name+"."+joint], row[name+".Hip"]))


class ActingTests(unittest.TestCase):
    def pair(self, choices, size):
        bundles = []
        for choice in choices:
            scene = variation(choice)
            source = deepcopy(scene)
            b = compile_stage(scene, *size, drawings=40)
            self.assertEqual(scene, source)
            self.assertEqual((b["fps"], len(b["frames"]), len(set(b["exposure"]))), (24, 72, 40))
            self.assertFalse(b["report"]["limits"])
            for f in (*scene["pins"], b["acting"]["peak"], *b["acting"]["ready"].values()):
                self.assertEqual(b["exposure"][f], f)
            for sample in b["report"]["contacts"][-1]["samples"]:
                self.assertLess(sample["after_m"], 1e-9)
                self.assertLess(sample["shift_m"], 1e-9)
            for row in b["frames"]:
                for actor, profile in b["actors"].items():
                    for side in ("R", "L"):
                        prefix = actor+"."+side
                        for j, k, length in (("Shoulder","Elbow",.318), ("Elbow","Wrist",.303),
                                             ("Hip","Knee",.452), ("Knee","Ankle",.445)):
                            self.assertAlmostEqual(dist(row[prefix+j], row[prefix+k]), length*profile["size"])
            bundles.append(b)
        left, right = bundles
        self.assertEqual(left["foley"], right["foley"])
        self.assertEqual([s["name"] for s in left["shots"]], [s["name"] for s in right["shots"]])
        self.assertEqual(left["report"]["shot_frames"], right["report"]["shot_frames"])
        return left, right

    def test_guard_changes_free_arm_recovery_and_cancels_retreat(self):
        hold, give = self.pair(("resist", "yield"), (360, 640))
        a, b = hold["frames"], give["frames"]
        self.assertEqual(a[:43], b[:43])
        self.assertEqual(hold["acting"]["ready"], {"kite": 53, "anvil": 59})
        self.assertEqual(give["acting"]["ready"], {"kite": 59, "anvil": 53})
        for f in range(42, 48):
            for wrist in ("kite.RWrist", "anvil.LWrist"):
                self.assertEqual(a[f][wrist], b[f][wrist])
        self.assertGreater(a[47]["kite.Hip"][0] - b[47]["kite.Hip"][0], .19)
        self.assertGreater(relative(a[47], "kite", "Neck")[0] - relative(b[47], "kite", "Neck")[0], .08)
        self.assertNotEqual(hold["poses"][47], give["poses"][47])
        for foot in ("RAnkle", "LAnkle", "RToe", "LToe"):
            k = "kite."+foot
            self.assertLess(max(dist(r[k], a[42][k]) for r in a[42:]), 1e-9)
            self.assertGreater(dist(b[71][k], b[42][k]), .2)
        original = variation("resist")
        original.pop("acting")
        frames, _, _, _ = stage_pose.pose(original)
        for name, wrist in (("anvil", "RWrist"), ("kite", "LWrist")):
            base = relative(frames[53], name, wrist)
            self.assertLess(dist(relative(a[42], name, wrist), relative(a[47], name, wrist)), 1e-9)
            early, late = (a,b) if name == "kite" else (b,a)
            self.assertLess(dist(relative(early[53], name, wrist), base), 1e-9)
            self.assertGreater(dist(relative(late[53], name, wrist), base), .03)

    def test_same_trial_then_different_empty_hand_and_owner(self):
        accept, refuse = self.pair(("accept", "refuse"), (640, 360))
        self.assertEqual(accept["frames"][:35], refuse["frames"][:35])
        self.assertNotEqual(accept["poses"][48], refuse["poses"][48])
        self.assertAlmostEqual(accept["frames"][71]["prop.keepsake"][0], .244)
        self.assertAlmostEqual(refuse["frames"][71]["prop.keepsake"][0], -.346)
        for bundle, transfer in ((accept, 45), (refuse, None)):
            event, = bundle["events"]
            self.assertEqual((event["end"], event["transfer"]), (45, transfer))
            self.assertEqual(bundle["foley"][0]["duration_frames"], 15)
            self.assertEqual(bundle["exposure"][44:46], [44, 45])
            for i, row in enumerate(bundle["frames"]):
                p = row["prop.keepsake"]
                if i < 45 or transfer is None:
                    self.assertAlmostEqual(dist(row[event["a"]], p), .164)
                if 30 <= i < 45 or (transfer and i >= 45):
                    self.assertAlmostEqual(dist(row[event["b"]], p), .156)
                if 30 <= i < 45:
                    self.assertLess(dist(event["point"][i-30][1], p), 1e-9)

    def test_choice_alone_and_moving_or_removing_the_cause(self):
        scene = variation("yield")
        edit = scene.pop("acting")
        original = stage_pose.pose(scene)[0]
        event = scene["events"][-1]
        for start in (42, 44):
            event["start"] = start
            a, b = [stage_pose.pose(dict(scene, acting=dict(edit, choice=c)))[0]
                    for c in ("yield", "resist")]
            self.assertEqual(a[:start+1], b[:start+1])
            self.assertLess(a[start+1]["kite.Hip"][0], b[start+1]["kite.Hip"][0])
        scene["events"].pop()
        with self.assertRaisesRegex(ValueError, "matching contact"):
            stage_pose.pose(dict(scene, acting=edit))
        # Authored retreat survives, the added compression does not.
        self.assertEqual(stage_pose.pose(scene)[0][47]["kite.Hip"], original[47]["kite.Hip"])

    def test_invalid_choices_or_clocks_fail_before_export(self):
        for change in (dict(event="high"), dict(choice="accept"), dict(plant=1), dict(wait=0),
                       dict(reaction=0), dict(recover=True), dict(partner_recover=50)):
            scene = variation("yield")
            scene["acting"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                stage_pose.pose(scene)
        scene = variation("accept")
        scene["acting"]["wait"] = 6
        with self.assertRaisesRegex(StagePlanError, "cut inside beat"):
            compile_stage(scene, 640, 360)
        scene["acting"].update(wait=0, reaction=12)
        with self.assertRaisesRegex(ValueError, "during shared contact"):
            stage_pose.pose(scene)
        scene = variation("refuse")
        scene["events"][0]["transfer"] = 42
        with self.assertRaisesRegex(ValueError, "solved result"):
            stage_pose.pose(scene)
        scene = variation("accept")
        scene["witness"] = {}
        scene["events"][0]["id"] = scene["acting"]["event"] = "strip"
        with self.assertRaisesRegex(ValueError, "witness track"):
            stage_pose.pose(scene)

    def test_unreachable_support_and_conflicting_gesture(self):
        scene = variation("resist")
        scene["actors"]["kite"]["RAnkle"] = [-.85,.2,.18]
        with self.assertRaisesRegex(ValueError, "stationary feet"):
            stage_pose.pose(scene)
        scene = variation("yield")
        scene["actors"]["kite"]["root"] = [-.5,1.3,0]
        with self.assertRaisesRegex(ValueError, "acting unreachable"):
            stage_pose.pose(scene)
        scene = variation("refuse")
        scene["events"].append(dict(scene["events"][0], id="other", a="saffron.LWrist",
                                    b="iris.RWrist", start=47, end=49, blend=0))
        with self.assertRaisesRegex(ValueError, "overlap"):
            stage_pose.pose(scene)

    def test_release_checks_intermediate_sweeps_and_exposed_drawings(self):
        scene = rehearsal()
        scene["acting"] = dict(event="tap", choice="yield", reaction=2, recover=4, partner_recover=4)
        scene["actors"]["zinc"]["LWrist"] = [[8,[0,1.25,0]],[9,[.12,1.6,0]],[10,[.24,1.25,0]]]
        scene["actors"]["ash"]["RWrist"] = [[8,[.24,1.25,0]],[9,[.12,.9,0]],[10,[0,1.25,0]]]
        compile_stage(scene, 640, 480, drawings=8, max_hold=5)
        with self.assertRaisesRegex(ValueError, "release intersects.*F11"):
            compile_stage(scene, 640, 480, drawings=7, max_hold=5)
        scene["actors"]["zinc"]["LWrist"][1][1][1] = 1.25
        scene["actors"]["ash"]["RWrist"][1][1][1] = 1.25
        with self.assertRaisesRegex(ValueError, "release intersects.*F9"):
            stage_pose.pose(scene)

    def test_recovered_wrists_can_clear_each_other_and_still_hit_the_prop(self):
        scene = rehearsal()
        scene["events"][0].update(kind="handoff", width=.04)
        # Final separation .18 m clears both .08 m gloves, but not the .04 m object.
        scene["actors"]["zinc"]["LWrist"] = [[7,[0,1.25,0]],[11,[.06,1.25,0]]]
        for choice, empty in (("accept", "zinc.LWrist"), ("refuse", "ash.RWrist")):
            scene["acting"] = dict(event="tap", choice=choice, reaction=2, recover=4, partner_recover=4)
            with self.assertRaisesRegex(ValueError, f"release intersects {empty}/prop.tap.*F11"):
                stage_pose.pose(scene)

    def test_stage_export_and_project_relative_variations(self):
        parser = argparse.ArgumentParser()
        stage_cli.register(parser.add_subparsers(dest="cmd"))
        root = Path(self.enterContext(TemporaryDirectory())) / "演出 test"
        root.mkdir()
        for choice, frame in (("resist", 47), ("refuse", 48)):
            edit = json.loads((EXAMPLES / (choice+".json")).read_bytes())
            (root/"scene.json").write_bytes((ROOT / edit["base"]).read_bytes())
            (root/"edit.json").write_text(json.dumps(dict(edit, base="scene.json")), encoding="utf-8")
            args = parser.parse_args(["stage", "edit.json", "--out", choice, "--drawings", "40"])
            summary = stage_cli.command(root, args)
            bundle = json.loads((root/choice/"bundle.json").read_bytes())
            self.assertEqual(summary["acting"], bundle["acting"])
            self.assertEqual(summary["acting"]["choice"], choice)
            data = json.loads((root/choice/"pose"/f"{frame:06}_keypoints.json").read_bytes())
            self.assertEqual(data, bundle["poses"][frame])
            self.assertNotEqual(data, compile_stage(json.loads((root/"scene.json").read_bytes()),
                                                    640, 360)["poses"][frame])
        for base in ("../scene.json", "edit.json", str(root/"scene.json")):
            (root/"edit.json").write_text(json.dumps(dict(edit, base=base)), encoding="utf-8")
            with self.assertRaises(ValueError):
                stage_cli.command(root, parser.parse_args(["stage","edit.json","--out","invalid"]))
            self.assertFalse((root/"invalid").exists())
