"""Local regressions for the blocking card, with optional staging integration."""
import json
import unittest
from pathlib import Path

from PIL import Image

import blocking_map as bm


def fixture(hips):
    camera = dict(eye=[0, 1, 2], look=[0, 1, 0], fov=90)
    rows = [{"red.Hip": p, "red.Head": [0, 2, 0], "red.Nose": [1, 2, 0],
             "blue.Hip": [0, 1, -1], "blue.LWrist": [i, 3, 0]} for i, p in enumerate(hips)]
    return dict(frames=rows, fps=10, width=100, height=100,
                actors={"red": dict(color="#ff8844"), "blue": dict(color="#00dddd")},
                shots=[dict(start=0, end=len(rows), name="front", camera=camera)])


class BlockingTest(unittest.TestCase):
    def test_labels_and_masks_follow_explicit_pose_order(self):
        from unittest.mock import patch
        import stage_render
        b = fixture([[0,1,0]])
        b["actor_order"] = ["red", "blue"]
        b = json.loads(json.dumps(b, sort_keys=True))
        self.assertEqual(bm.layout(b,0)[1]["actors"]["red"]["label"], "A")
        with (patch.object(stage_render,"browser"), patch.object(stage_render,"snapshot") as snap,
              patch.object(stage_render,"_encode",side_effect=lambda b,p,draw: draw(0))):
            stage_render.export(b,Path("unused"),["masks"],[])
        self.assertEqual([c.args[-1] for c in snap.call_args_list], ["mask:red", "mask:blue"])

    def test_return_trip_and_cut(self):
        b = fixture([[x, 1, 0] for x in (0, 3, 5, 3, 0, -4, -3, 0)])
        b["shots"][0]["end"] = 7
        b["shots"].append(dict(b["shots"][0], start=7, end=8))
        image, r = bm.layout(b, 2)
        self.assertIsInstance(image, Image.Image)
        self.assertEqual(image.size, (1600, 900))
        json.dumps(r, allow_nan=False)
        first, last = r["actors"]["red"]["offscreen"]
        self.assertEqual((first["start"], first["end"], first["return_frame"]), (1, 4, 4))
        self.assertEqual((first["seconds"], first["path_m"], first["to_return_m"]), (.3, 4, 7))
        self.assertEqual((last["start"], last["end"], last["path_m"]), (5, 7, 1))
        self.assertIsNone(last["return_frame"])
        self.assertIsNone(last["to_return_m"])
        self.assertEqual(bm.layout(b, 7)[1]["actors"]["red"]["offscreen"], [])

    def test_edges_occlusion_and_in_place_motion(self):
        b = fixture([[0, y, 0] for y in (1, 3, 4, 5, -1, -2)])
        r = bm.layout(b, 3)[1]["actors"]
        self.assertEqual(r["blue"]["offscreen"], [])  # same ray, farther away
        self.assertEqual(r["blue"]["path_m"], 0)
        self.assertEqual(r["red"]["facing_xz"], [1, 0])
        self.assertEqual([(s["side"], s["path_m"], s["start"], s["end"])
                          for s in r["red"]["offscreen"]], [("top", 0, 2, 4), ("bottom", 0, 5, 6)])
        b = fixture([[x, 1, z] for x, z in ((-2, 0), (2, 0), (0, 2), (0, 3))])
        self.assertEqual(bm.layout(b, 3)[1]["actors"]["red"]["offscreen"][0]["start"], 2)
        b["width"] = 50
        self.assertEqual(bm.layout(b, 0)[1]["actors"]["red"]["outside"], "left")

    def test_holds_swaps_and_landmark(self):
        b = fixture([[-3, 1, 0], [8, 1, 0], [3, 1, 0]])
        for i, row in enumerate(b["frames"]):
            row["blue.Hip"] = [3-3*i, 1, -.5]
        b.update(exposure=[0, 0, 2], landmarks={"Gate": [1, 0, 3]})
        b["events"] = [dict(a="red.Hip", b="blue.LWrist", start=0, end=1, kind="miss", id="pass")]
        image, r = bm.layout(b, 1)
        self.assertEqual(r["source_frame"], 0)
        self.assertIsNone(r["actions"][0]["outside"]["blue.LWrist"])
        self.assertEqual(r["actors"]["red"]["path_m"], 6)
        self.assertEqual(bm.layout(b, 2)[1]["actors"]["red"]["label"], "A")
        b.pop("landmarks")
        self.assertNotEqual(image.tobytes(), bm.layout(b, 1)[0].tobytes())
        for value in (-1, 3):
            with self.assertRaises(ValueError):
                bm.layout(b, value)

    def test_slice_overhead(self):
        camera = dict(eye=[0, 3, 0], look=[0, 0, 0], fov=90)
        planes = bm._frustum(camera, .5)
        points = bm._slice(planes, 1, (-5, -5, 5, 5))
        self.assertEqual({(round(x, 6), round(z, 6)) for x, z in points},
                         {(-1, -2), (-1, 2), (1, -2), (1, 2)})
        self.assertEqual(bm._slice(planes, 4, (-5, -5, 5, 5)), [])


class RehearsalTest(unittest.TestCase):
    def test_parry(self):
        try:
            import stage_camera
            import stage_pose
        except ModuleNotFoundError as exc:
            if exc.name not in ("stage_pose", "stage_camera"):
                raise
            self.skipTest("staging modules not installed")
        path = Path(stage_pose.__file__).resolve().parents[1] / "docs/staging/parry.json"
        if not path.exists():
            self.skipTest("parry fixture not installed")
        scene = json.loads(path.read_text(encoding="utf-8"))
        rows, before, _, _ = stage_pose.pose(scene)
        for camera in scene["cameras"].values():
            for aspect in (9/16, 16/9):
                planes = bm._frustum(camera, aspect)
                for row in rows:
                    for name in scene["actors"]:
                        p = row[name+".Hip"]
                        u, v, depth = stage_camera.project(p, camera, aspect)
                        self.assertEqual(bm._outside(planes, p) is None,
                                         depth > 0 and 0 <= u <= 1 and 0 <= v <= 1)
        b = dict(scene, frames=rows, before=before, width=1080, height=1920,
                 exposure=list(range(len(rows))),
                 shots=[dict(start=0, end=72, camera=scene["cameras"]["wide"])])
        r = bm.layout(b, 18)[1]
        self.assertEqual([(s["start"], s["end"]) for s in r["actors"]["jade"]["offscreen"]],
                         [(0, 27), (39, 45), (69, 72)])
        self.assertEqual(r["actions"][0]["outside"], {"ember.RWrist": None, "jade.LWrist": None})
        self.assertEqual(r["actors"]["jade"]["outside"], "right")


if __name__ == "__main__":
    unittest.main()
