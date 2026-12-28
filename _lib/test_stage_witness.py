"""Local regressions for hanging markers. No renderer required."""

import json
import math
import os
from pathlib import Path
import unittest

from stage_witness import solve


WRIST = "actor.RWrist"
ITEM = dict(top=[0, 2, 0], length=.4, width=.04, wrists=[WRIST])
SCENE = Path(os.environ.get("STAGE_PARRY", Path(__file__).parents[1] / "docs/staging/parry.json"))


def bundle(xs, y=1.7, z=0., size=1.):
    return dict(fps=24, frames=[{WRIST: [x, y, z]} for x in xs], actors={"actor": {"size": size}})


class WitnessTests(unittest.TestCase):
    def test_fast_pass_between_samples(self):
        # Entire contact falls within one rotation step. Neither sample overlaps.
        b = bundle([-11, 9, 9])
        b["exposure"] = [0, 0, 2]
        original = json.dumps(b)
        result = solve(b, ITEM)
        hit, = result["hits"]
        self.assertEqual((hit["frame"], hit["leave"], hit["direction"]), (1, 1, 1))
        self.assertAlmostEqual(hit["time"], .545)
        self.assertAlmostEqual(hit["leave_time"], .555)
        self.assertLess(math.dist(hit["point"], [-.02, 1.7, 0.]), 1e-12)
        self.assertEqual(result["pins"], [0, 1])
        self.assertFalse(any(f["touching"] for f in result["frames"]))
        self.assertGreater(result["frames"][1]["angle"], 0)
        self.assertEqual(json.dumps(b), original)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_depth_and_rounded_corner(self):
        for b in (bundle([-.3, .3], z=.0901), bundle([-.3, .3], y=1.54, z=.07),
                  bundle([-.3, .3], y=2.081), bundle([-.3, -.1001])):
            r = solve(b, dict(ITEM, depth=.01))
            self.assertFalse(r["hits"])
            self.assertTrue(all(f["angle"] == 0 for f in r["frames"]))
        b = bundle([-.3, .3], z=.085)
        self.assertFalse(solve(b, ITEM)["hits"])
        self.assertTrue(solve(b, dict(ITEM, depth=.01))["hits"])
        self.assertTrue(solve(bundle([-.3, .3], z=.085, size=1.1), ITEM)["hits"])

    def test_sustained_contact_and_reentry(self):
        b = bundle([-.3, 0, .01, -.01, 0, .3, .3, 0])
        r = solve(b, dict(ITEM, gain=.05))
        self.assertEqual([(h["frame"], h["leave"], h["direction"]) for h in r["hits"]],
                         [(1, 5, 1), (7, None, -1)])
        self.assertEqual([i for i, f in enumerate(r["frames"]) if f["touching"]], [1, 2, 3, 4, 7])
        self.assertTrue({0, 1, 4, 5, 6, 7}.issubset(r["pins"]))

    def test_initial_contact_and_exact_boundary(self):
        r = solve(bundle([0, .10, .10, .2]), ITEM)
        h, = r["hits"]
        self.assertEqual((h["time"], h["leave_time"], h["leave"]), (0, 2, 3))
        self.assertTrue(all(f["angle"] == 0 for f in r["frames"]))

    def test_plane_is_independent_of_strip(self):
        r = solve(bundle([.2, 0, .2, 0, 0, -.1, .1], y=1.4), ITEM)
        self.assertEqual([(e["frame"], e["kind"], e["direction"]) for e in r["crossings"]],
                         [(5, "cross", -1), (6, "return", 1)])
        self.assertTrue(all(e["below"] for e in r["crossings"]))
        self.assertEqual(r["frames"][5]["distance"][WRIST], -.1)
        self.assertFalse(r["hits"])

    def test_two_independent_spheres(self):
        b = bundle([-.25, 0, 0])
        for f in b["frames"]:
            f["prop.pass"] = [-f[WRIST][0], 1.7, 0]
        item = dict(ITEM, wrists=[WRIST, "prop.pass"], radii={"prop.pass": .08})
        r = solve(b, item)
        self.assertEqual([h["direction"] for h in r["hits"]], [1, -1])
        self.assertEqual(r["frames"][-1]["angle"], 0)
        self.assertEqual(r["frames"][-1]["touching"], item["wrists"])

    def test_restoring_motion_and_decay(self):
        r = solve(bundle([-.3] + [.3]*49), dict(ITEM, frequency=1, damping=2))
        f = r["frames"]
        self.assertGreater(f[6]["angle"], 0)
        self.assertLess(f[18]["angle"], 0)
        self.assertAlmostEqual(f[30]["angle"], f[6]["angle"] * math.exp(-2))
        for row in f:
            self.assertAlmostEqual(math.dist(row["top"], row["bottom"]), ITEM["length"])

    def test_bad_config(self):
        for change in (dict(length=0), dict(depth=-1), dict(top=[1, 2, math.nan]),
                       dict(damping=-1), dict(frequency=0), dict(wrists=[WRIST, WRIST])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                solve(bundle([0]), ITEM | change)

    @unittest.skipUnless(SCENE.is_file(), "set STAGE_PARRY to the original rehearsal scene")
    def test_parry(self):
        from stage_bundle import compile_stage

        b = compile_stage(json.loads(SCENE.read_text(encoding="utf-8")), 1920, 1080)
        item = dict(top=[0, 1.99, .12], length=.41, width=.056, depth=.005,
                    wrists=["jade.LWrist", "ember.RWrist"])
        r = solve(b, item)
        h, = r["hits"]
        self.assertEqual((h["wrist"], h["frame"], h["leave"], h["direction"]),
                         ("jade.LWrist", 32, 34, -1))
        self.assertTrue(all(f["angle"] == 0 for f in r["frames"][:32]))
        self.assertLess(r["frames"][33]["bottom"][0], -.08)
        self.assertLess(abs(r["frames"][-1]["angle"]), .01)
        self.assertEqual([(e["wrist"], e["frame"], e["kind"]) for e in r["crossings"] if e["below"]],
                         [("jade.LWrist", 51, "cross"), ("jade.LWrist", 59, "return")])
        self.assertEqual(r["pins"], [31, 32, 33, 34, 50, 51, 58, 59])
        self.assertFalse(solve(b, dict(item, top=[0, 2.04, .12]))["hits"])


if __name__ == "__main__":
    unittest.main()
