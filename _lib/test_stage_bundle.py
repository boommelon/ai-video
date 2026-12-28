"""Small original two-actor rig. No files, rendering or audio dependencies."""
import json
import unittest
from copy import deepcopy
from math import radians, tan

if __package__:
    from .stage_bundle import StagePlanError, compile_stage
else:
    from stage_bundle import StagePlanError, compile_stage


def rehearsal():
    def actor(x):
        return dict(root=[x, .8, 0], body=[0, 0, 0], color="#c3821a",
                    RAnkle=[x-.1, .08, 0], LAnkle=[x+.1, .08, 0],
                    RWrist=[x-.25, 1, .25], LWrist=[x+.25, 1, .25])

    left, right = actor(-.4), actor(.52)
    left["LWrist"] = [0, 1.25, 0]
    right["RWrist"] = [.24, 1.25, 0]
    right["LWrist"] = [[0, [.7, 1, .2]], [12, [.8, 1.5, .2], "linear"]]
    event = dict(id="tap", a="zinc.LWrist", b="ash.RWrist", start=5, end=8, blend=0,
                 kind="block", material="wood", point=[.12, 1.25, 0], normal=[2, 0, 0])
    cameras = {name: dict(eye=[0, 1.25, z], look=[0, 1.25, 0], fov=45)
               for name, z in (("front", 3), ("rear", -3))}
    return dict(fps=25, frames=13, actors={"zinc": left, "ash": right}, events=[event],
                cameras=cameras, directing=dict(focus=["zinc.Head", "ash.Head"]))


def cut(t):
    return [dict(end=t, cameras=["front"]), dict(end=13, cameras=["rear"])]


class BundleTests(unittest.TestCase):
    def test_report_and_alternative(self):
        scene = rehearsal()
        scene["actors"]["zinc"]["RAnkle"] = [-3, 0, 0]
        original = deepcopy(scene)
        b = compile_stage(scene, 640, 480)
        self.assertEqual(scene, original)
        self.assertEqual(b["exposure"], list(range(13)))
        self.assertEqual(b["actors"]["zinc"], {"color": "#c3821a", "size": 1.0})
        self.assertNotEqual(b["before"][5]["zinc.LWrist"], b["frames"][5]["zinc.LWrist"])
        report = b["report"]
        self.assertEqual(report["limits"][0]["joint"], "zinc.RAnkle")
        sample = report["contacts"][0]["samples"][0]
        self.assertAlmostEqual(sample["before_m"], .08)
        self.assertAlmostEqual(sample["after_m"], 0)
        self.assertNotEqual(b["shots"], b["alternative"])
        self.assertLessEqual(report["cost"], report["alternative_cost"])
        json.dumps(b, allow_nan=False)

    def test_cut_holds_and_output_pixels(self):
        scene = rehearsal()
        scene["directing"]["shots"] = cut(3)
        b = compile_stage(scene, 640, 480, drawings=9)
        self.assertEqual(b["report"]["shot_frames"], [3, 10])
        self.assertEqual(b["alternative"], [])
        self.assertEqual(len(set(b["exposure"])), 9)
        self.assertEqual(len(b["poses"]), 13)
        for t in (0, 3, 4, 5, 7, 8, 12):
            self.assertEqual(b["exposure"][t], t)
        focal = 240 / tan(radians(22.5))
        for t, i in enumerate(b["exposure"]):
            self.assertTrue(0 <= t-i < 3)
            pose = b["poses"][t]
            self.assertEqual(pose["version"], 1.3)
            self.assertEqual([p["person_id"] for p in pose["people"]], [[0], [1]])
            sign = 1 if t < 3 else -1
            for p, name in zip(pose["people"], ("zinc", "ash"), strict=True):
                values = p["pose_keypoints_2d"]
                self.assertEqual(len(values), 54)
                self.assertEqual(values[42:], [0]*12)
                x, y, z = b["frames"][i][name+".LWrist"]
                self.assertAlmostEqual(values[21], 320 + sign*x*focal/(3-sign*z))
                self.assertAlmostEqual(values[22], 240 - (y-1.25)*focal/(3-sign*z))
                self.assertEqual(values[23], 1)
        with self.assertRaisesRegex(ValueError, "drawings"):
            compile_stage(scene, 640, 480, drawings=6)

    def test_camera_conflicts_and_extra_beat(self):
        scene = rehearsal()
        scene["directing"]["beats"] = [dict(frame=2, points=["ash.Head"], before=1)]
        for t in (2, 5, 6, 8):
            scene["directing"]["shots"] = cut(t)
            with self.assertRaisesRegex(StagePlanError, f"cut inside beat at frame {t}"):
                compile_stage(scene, 640, 480)
        scene["directing"]["shots"] = cut(9)
        b = compile_stage(scene, 640, 480, drawings=10)
        self.assertEqual(b["exposure"][2], 2)
        self.assertEqual(b["report"]["shot_frames"], [9, 4])

    def test_drawing_choice_follows_view(self):
        scene = rehearsal()
        actor = scene["actors"]["zinc"]
        scene.update(events=[], frames=7, actors={"zinc": actor}, directing=dict(focus=["zinc.Head"]))
        # The same translation steps along X at F2 and Z at F4.
        for k in ("root", "LAnkle", "RAnkle", "LWrist", "RWrist"):
            x, y, z = actor[k]
            actor[k] = [[1, [x, y, z]], [2, [x+.2, y, z]],
                        [3, [x+.2, y, z]], [4, [x+.2, y, z+.2]]]
        for eye, key in (([0, 1, 5], 2), ([5, 1, 0], 4)):
            scene["cameras"] = {"only": dict(eye=eye, look=[0, 1, 0], fov=45)}
            b = compile_stage(scene, 640, 480, drawings=3, max_hold=5)
            self.assertEqual(set(b["exposure"]), {0, key, 6})

    def test_glove_margin_rejection_and_offscreen_points(self):
        scene = rehearsal()
        scene["directing"]["focus"] = ["zinc.LWrist"]
        # Both centres fit at F4, but the right glove reaches beyond the edge.
        with self.assertRaises(StagePlanError) as caught:
            compile_stage(scene, 110, 480)
        report = caught.exception.report
        self.assertIn("frame 4", report["failure"])
        self.assertIn("ash.RWrist outside", report["rejected"][0]["reason"])
        scene["events"] = []
        b = compile_stage(scene, 110, 480)
        values = b["poses"][0]["people"][0]["pose_keypoints_2d"]
        self.assertEqual(values[:3], [0, 0, 0])
        self.assertEqual(values[21:24], [55, 240, 1])

    def test_eye_plane_and_negative_depth(self):
        scene = rehearsal()
        scene.update(events=[], directing=dict(focus=["zinc.LWrist"]),
                     cameras={"close": dict(eye=[0, 1.25, .25], look=[0, 1.25, 0], fov=90)})
        scene["actors"]["ash"]["RWrist"] = [0, 1.25, .30]
        b = compile_stage(scene, 640, 480)
        for person in b["poses"][0]["people"]:
            self.assertEqual(person["pose_keypoints_2d"][12:15], [0, 0, 0])

    def test_foley_in_metres_and_final_camera_pan(self):
        scene = rehearsal()
        for t, sign in ((3, -1), (9, 1)):
            scene["directing"]["shots"] = cut(t)
            cue, = compile_stage(scene, 640, 480, drawings=9)["foley"]
            self.assertEqual((cue["frame"], cue["duration_frames"]), (5, 3))
            self.assertAlmostEqual(cue["speed"], 2.)
            self.assertAlmostEqual(cue["normal_speed"], 2.)
            self.assertAlmostEqual(cue["pan"], sign*.12/(3*tan(radians(22.5))*640/480))
        scene["events"][0].update(kind="handoff", width=.04)
        b = compile_stage(scene, 640, 480)
        cue, = b["foley"]
        self.assertEqual(cue["kind"], "block")
        self.assertTrue(0 < cue["speed"] <= .25)
        self.assertIn("prop.tap", b["frames"][0])

    def test_no_false_impacts_and_slide(self):
        scene = rehearsal()
        event = scene["events"][0]
        event["kind"] = "miss"
        self.assertEqual(compile_stage(scene, 640, 480)["foley"], [])
        event["kind"] = "hit"
        for x in (.04, .05):  # Stationary relative to the other hand, then separating.
            scene["actors"]["zinc"]["LWrist"] = [x, 1.25, 0]
            scene["actors"]["ash"]["RWrist"] = [.24-x, 1.25, 0]
            self.assertEqual(compile_stage(scene, 640, 480)["foley"], [])
        event["kind"] = "slide"
        scene["actors"]["zinc"]["LWrist"] = [.04, 1.29, 0]
        scene["actors"]["ash"]["RWrist"] = [.20, 1.25, 0]
        cue, = compile_stage(scene, 640, 480)["foley"]
        self.assertEqual(cue["normal_speed"], 0)
        self.assertAlmostEqual(cue["speed"], 1.)

    def test_missing_the_other_hand_still_requires_both_in_frame(self):
        scene = rehearsal()
        scene["events"][0]["kind"] = "miss"
        scene["directing"]["focus"] = ["zinc.LWrist"]
        with self.assertRaises(StagePlanError):
            compile_stage(scene, 80, 480)

    def test_release_may_move_away_but_not_through_a_contact(self):
        scene = rehearsal()
        event = scene["events"][0]
        event.update(kind="miss", end=6)
        left, right = [.04, 1.25, 0], [.2, 1.25, 0]
        scene["actors"]["zinc"]["LWrist"] = [[4,left],[5,[0,1.25,0]]]
        scene["actors"]["ash"]["RWrist"] = [[4,right],[5,[.24,1.25,0]]]
        self.assertEqual(compile_stage(scene, 640, 480)["foley"], [])
        scene["actors"]["zinc"]["LWrist"][-1][1][0] = .24
        scene["actors"]["ash"]["RWrist"][-1][1][0] = 0
        with self.assertRaisesRegex(ValueError, "path to F5"):
            compile_stage(scene, 640, 480)

    def test_sweep_into_single_frame_miss(self):
        scene = rehearsal()
        event = scene["events"][0]
        event.update(kind="miss", end=6, show_approach=True)
        left, right = [0, 1.25, 0], [.24, 1.25, 0]
        scene["actors"]["zinc"]["LWrist"] = [[4,left],[5,right]]
        scene["actors"]["ash"]["RWrist"] = [[4,right],[5,left]]
        with self.assertRaisesRegex(ValueError, "path to F5"):
            compile_stage(scene, 640, 480)
        event.update(start=0, end=1)
        self.assertEqual(compile_stage(scene, 640, 480)["foley"], [])

    def test_held_drawings_cannot_jump_through_a_miss(self):
        scene = rehearsal()
        scene["events"][0].update(kind="miss", end=8)
        left, right = [0, 1.25, 0], [.24, 1.25, 0]
        scene["actors"]["zinc"]["LWrist"] = [[5,left],[6,[.12,1.5,0]],[7,right]]
        scene["actors"]["ash"]["RWrist"] = [[5,right],[6,[.12,1.,0]],[7,left]]
        compile_stage(scene, 640, 480)
        with self.assertRaisesRegex(ValueError, "path to F7"):
            compile_stage(scene, 640, 480, drawings=6, max_hold=5)

    def test_crossing_inside_a_miss_between_integer_frames(self):
        scene = rehearsal()
        scene["events"][0]["kind"] = "miss"
        left, right = [0, 1.25, 0], [.24, 1.25, 0]
        scene["actors"]["zinc"]["LWrist"] = [[5,left],[6,right]]
        scene["actors"]["ash"]["RWrist"] = [[5,right],[6,left]]
        with self.assertRaisesRegex(ValueError, "path to F6"):
            compile_stage(scene, 640, 480)

    def test_prop_tracks_the_final_recipient_wrist_independent_of_event_order(self):
        from pathlib import Path
        from math import dist
        scene = json.loads((Path(__file__).parents[1]/"docs/staging/handoff.json").read_bytes())
        scene["events"].append(dict(id="tap", a="saffron.RWrist", b="iris.LWrist",
            normal=[0,1,0], start=55, end=58, kind="block", material="wood",
            point=[.08,1.2,.27], blend=0))
        first = compile_stage(scene, 640, 360)
        scene["events"].reverse()
        second = compile_stage(scene, 640, 360)
        self.assertEqual(first["frames"],second["frames"])
        for i,row in enumerate(first["frames"]):
            self.assertEqual(row["prop.keepsake"], first["before"][i]["prop.keepsake"])
            if i >= 42:
                self.assertAlmostEqual(dist(row["prop.keepsake"],row["iris.LWrist"]),.156)

    def test_single_frame_contact(self):
        scene = rehearsal()
        scene["frames"] = 1
        scene["actors"]["ash"]["LWrist"] = [.7, 1, .2]
        scene["events"][0].update(start=0, end=1)
        b = compile_stage(scene, 640, 480, drawings=1)
        self.assertEqual(b["foley"], [])
        self.assertEqual(b["exposure"], [0])
        self.assertEqual(b["report"]["pins"], [0])
