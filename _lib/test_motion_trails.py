"""Pixel regressions for the optional presentation layer."""
from copy import deepcopy
import json
from math import atan, degrees
from pathlib import Path
import unittest

from PIL import Image, ImageChops

from motion_trails import overlay


def sweep(xs, width=480, height=320):
    # At z=0 the view spans exactly two metres vertically.
    camera = dict(eye=[0, 0, 4], look=[0, 0, 0], fov=degrees(2*atan(.25)))
    frames = [{"a.RWrist": [x, 0, 0]} for x in xs]
    return dict(fps=24, width=width, height=height, frames=frames,
                actors={"a": dict(color="#12bbe4", size=1.)}, events=[],
                shots=[dict(start=0, end=len(xs), camera=camera, name="front")],
                exposure=list(range(len(xs))), poses=[{"people": []} for x in xs])


def touch(kind):
    # A slow closing motion isolates the echo from any speed strokes.
    b = sweep([-.20, -.18] + [-.16]*6)
    b["actors"]["a"]["size"] = 2.
    b["actors"]["b"] = dict(color="#ee6030", size=1.)
    for row in b["frames"]:
        row["b.LWrist"] = [.08, 0, 0]
    b["events"] = [dict(id="beat", kind=kind, start=2, end=5, a="a.RWrist",
                        b="b.LWrist", point=[1., .5, 0], normal=[1, 0, 0])]
    return b


class MotionTrailsTest(unittest.TestCase):
    def test_direction_pixels_and_clean_pass(self):
        for w, h in ((480, 320), (320, 480)):
            for sign in (1, -1):
                with self.subTest(width=w, sign=sign):
                    b = sweep([sign*x for x in (-.55, -.4, -.2, 0)], w, h)
                    unchanged = deepcopy(b)
                    base = Image.new("RGBA", (w, h), "#131724")
                    original = base.copy()
                    ink = overlay(b, 3)
                    self.assertEqual((ink.mode, ink.size), ("RGBA", base.size))
                    result = Image.alpha_composite(base, ink)
                    diff = ImageChops.difference(base.convert("RGB"), result.convert("RGB"))
                    x0, y0, x1, y1 = diff.getbbox()
                    if sign > 0:
                        self.assertLess(x1, w//2)
                    else:
                        self.assertGreater(x0, w//2)
                    self.assertTrue(y0 < h//2 < y1)
                    self.assertEqual(base.tobytes(), original.tobytes())
                    self.assertEqual(b, unchanged)
                    self.assertIsNone(overlay(b, 0).getbbox())

    def test_speed_controls_length_and_density(self):
        slow, fast = (overlay(sweep([-i*step for i in range(4, -1, -1)]), 4)
                      .getchannel("A") for step in (.06, .16))
        self.assertLess(fast.getbbox()[0], slow.getbbox()[0])
        self.assertGreater(sum(fast.histogram()[80:]), sum(slow.histogram()[80:]))
        # The taper should put most ink near the current glove.
        self.assertGreater(sum(fast.crop((195, 130, 240, 190)).histogram()[40:]),
                           sum(fast.crop((140, 130, 185, 190)).histogram()[40:]))

    def test_stop_hold_and_reversal(self):
        b = sweep([-.5, -.25, 0, 0, -.22])
        self.assertIsNone(overlay(b, 3).getbbox())
        b["exposure"][3] = 2
        self.assertEqual(overlay(b, 2).tobytes(), overlay(b, 3).tobytes())
        b["frames"][3]["a.RWrist"][0] = .05
        self.assertGreater(overlay(b, 4).getbbox()[0], 205)

    def test_camera_only_and_cut(self):
        b = sweep([0]*5)
        b["shots"][0]["end"] = 2
        b["shots"].append(dict(start=2, end=5, name="side",
                               camera=dict(eye=[2, 1, 4], look=[.5, 0, 0], fov=34)))
        for i in range(5):
            b["poses"][i]["people"].append(dict(pose_keypoints_2d=[i*10, 20, 1]*18))
            self.assertIsNone(overlay(b, i).getbbox())
        b["frames"][1]["a.RWrist"][0] = -.4
        self.assertIsNone(overlay(b, 2).getbbox())
        self.assertIsNone(overlay(b, 3).getbbox())
        b = touch("hit")
        b["shots"] = [dict(b["shots"][0], end=3), dict(b["shots"][0], start=3)]
        self.assertIsNotNone(overlay(b, 2).getbbox())
        for i in (3, 4):
            self.assertIsNone(overlay(b, i).getbbox())

    def test_contact_on_solved_surface_and_fade(self):
        for kind in ("block", "hit"):
            b = touch(kind)
            alpha = overlay(b, 2).getchannel("A")
            x0, y0, x1, y1 = alpha.getbbox()
            self.assertAlmostEqual((x0+x1)/2, 240, delta=2)
            self.assertAlmostEqual((y0+y1)/2, 160, delta=2)
            self.assertLess(x1-x0, y1-y0)
            self.assertLess(y1-y0, 120)
            self.assertGreater(alpha.getextrema()[1], overlay(b, 4).getchannel("A").getextrema()[1])
            self.assertIsNotNone(overlay(b, 4).getbbox())
            self.assertIsNone(overlay(b, 6).getbbox())

    def test_no_false_impact(self):
        for kind in ("miss", "slide", "handoff"):
            b = touch(kind)
            self.assertEqual(overlay(b, 2).tobytes(), overlay(dict(b, events=[]), 2).tobytes())
        b = touch("hit")
        for row in b["frames"]:
            row["b.LWrist"][0] = .2
        self.assertIsNone(overlay(b, 2).getbbox())
        b = touch("hit")
        b["frames"] = [b["frames"][4]]*8
        self.assertIsNone(overlay(b, 2).getbbox())

    def test_face_and_eye_plane(self):
        b = sweep([-.6, -.4, -.2, 0])
        b["frames"][3]["a.Head"] = [-.3, 0, 0]
        ink = overlay(b, 3)
        self.assertIsNotNone(ink.getbbox())
        self.assertIsNone(ink.crop((175, 150, 210, 170)).getbbox())
        for z in (4, 5):
            b["frames"][3]["a.RWrist"][2] = z
            self.assertIsNone(overlay(b, 3).getbbox())

    def test_parry_exchanges(self):
        import stage_pose
        from stage_bundle import compile_stage

        sample = Path(stage_pose.__file__).resolve().parents[1] / "docs/staging/parry.json"
        scene = json.loads(sample.read_bytes())
        for w, h in ((480, 270), (270, 480)):
            b = compile_stage(scene,w,h)
            for i in (16, 17, 32, 33, 34, 49, 50):
                with self.subTest(width=w, frame=i):
                    raw = overlay(dict(b, events=[]), i)
                    layer = overlay(b, i)
                    # At F34 the wrist has reversed. There should be neither
                    # a trailing arc through the glove nor a false impact.
                    self.assertEqual(layer.getbbox() is None, i == 34)
                    self.assertEqual(raw.tobytes() == layer.tobytes(), 32 <= i < 35)


if __name__ == "__main__":
    unittest.main()
