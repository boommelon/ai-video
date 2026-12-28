"""Synthetic world-space cameras, no render or file I/O."""

import json
import unittest
from itertools import pairwise, product
from math import dist

if __package__:
    from .stage_camera import plan, project
else:
    from stage_camera import plan, project


FRONT = {"eye": [0, 0, 4], "look": [0, 0, 0], "fov": 90}


def exchange():
    """Two contacts between moving markers behind a third performer's torso."""
    frames = []
    for t in range(24):
        x = 0.44 * max(-1, min(1, (t - 11.5) / 4))
        gap = min(0.40, 0.055 * min(abs(t - 5), abs(t - 18)))
        frames.append(
            {
                "A": [x - 0.65, 1.85, 0],
                "B": [x + 0.65, 1.85, 0],
                "left": [x - gap, 1.2, 0],
                "right": [x + gap, 1.2, 0],
                "hip": [0, 0.6, 1.5],
                "collar": [0, 1.35, 1.5],
            }
        )
    cameras = {
        k: {"eye": [x, 1.4, 5], "look": [x * 0.06, 1.5, 0], "fov": 56}
        for k, x in (("west", -1.5), ("front", 0), ("east", 1.5))
    }
    beats = [
        {"frame": t, "points": ["left", "right"], "before": 2, "after": 2, "radius": 0.08} for t in (5, 18)
    ]
    options = {
        "aspect": 9 / 16,
        "focus": ["A", "B", "left", "right"],
        "axis": ["A", "B"],
        "bodies": [("hip", "collar", 0.34)],
        "beats": beats,
        "min_frames": 5,
    }
    return frames, cameras, options


def signature(edit):
    return [(s["name"], s["end"]) for s in edit["shots"]]


def contact_clearance(edit, frames):
    # Independent horizontal section through the vertical torso. Check that
    # the closest point lies inside both finite segments in this fixture.
    for shot in edit["shots"]:
        x, y, z = shot["camera"]["eye"]
        for t in range(shot["start"], shot["end"]):
            if min(abs(t - 5), abs(t - 18)) > 2:
                continue
            gaps = []
            for name in ("left", "right"):
                px, py, _ = frames[t][name]
                dx = px - x
                f = ((1.5 - z) * (-z) - x * dx) / (dx**2 + z**2)
                assert 0 < f < 1 and 0.6 < y + f * (py - y) < 1.35
                gaps.append(dist((x + f * dx, z * (1 - f)), (0, 1.5)) - 0.34)
            yield min(gaps)


class ProjectionTests(unittest.TestCase):
    def test_orientation_depth_and_aspect(self):
        self.assertEqual(project([0, 0, 0], FRONT, 2), (0.5, 0.5, 4))
        for p, expected in [([-8, 4, 0], (0, 0)), ([8, -4, 0], (1, 1))]:
            self.assertLess(dist(project(p, FRONT, 2)[:2], expected), 1e-12)
        self.assertAlmostEqual(project([1, 0, 2], FRONT, 0.5)[0], 1)
        self.assertLess(project([0, 0, 5], FRONT, 1)[2], 0)
        self.assertGreater(project([5, 0, 0], FRONT, 1)[0], 1)
        side = dict(FRONT, eye=[4, 0, 0])
        self.assertAlmostEqual(project([0, 0, 2], side, 1)[0], 0.25)
        top = dict(FRONT, eye=[0, 4, 0])
        self.assertAlmostEqual(project([0, 0, 2], top, 1)[1], 0.75)

    def test_invalid_input(self):
        for cam in [
            dict(FRONT, fov=180),
            dict(FRONT, eye=[0, 0, 0]),
            dict(FRONT, look=[0, float("nan"), 0]),
        ]:
            with self.assertRaises(ValueError):
                project([1, 2, 3], cam, 1)
        with self.assertRaises(ValueError):
            project([0, 0, 4], FRONT, 1)
        with self.assertRaises(ValueError):
            project([0, 0, 0], FRONT, 0)


class PlanningTests(unittest.TestCase):
    def test_exchange_and_ablation(self):
        frames, cams, options = exchange()
        result = plan(frames, cams, **options)
        best, runner = result["plans"]
        json.dumps(result, allow_nan=False)
        self.assertEqual(signature(best), [("west", 12), ("east", 24)])
        self.assertIn(signature(runner), [[("west", t), ("east", 24)] for t in (11, 13)])
        for t in (11, 13):
            locked = plan(frames, cams, **options, shots=[{"end": t}, {"end": 24}])
            self.assertAlmostEqual(locked["plans"][0]["cost"], runner["cost"])
        self.assertLess(best["cost"], runner["cost"])
        for edit in result["plans"]:
            self.assertAlmostEqual(edit["cost"], sum(sum(s["costs"].values()) for s in edit["shots"]))
            gaps = list(contact_clearance(edit, frames))
            self.assertEqual(len(gaps), 10)
            self.assertAlmostEqual(min(gaps), 0.323088, places=6)
        baseline = plan(frames, cams, **(options | {"bodies": []}))["plans"][0]
        self.assertEqual(signature(baseline), [("front", 24)])
        self.assertLess(max(contact_clearance(baseline, frames)), 0)
        self.assertAlmostEqual(min(contact_clearance(baseline, frames)), -0.109501, places=6)
        self.assertEqual(result, plan(frames, dict(reversed(cams.items())), **options))

    def test_fixed_intervals_and_no_solution(self):
        frames, cameras, options = exchange()
        shots = [{"end": 10, "cameras": ["west"]}, {"end": 24, "cameras": ["front", "east"]}]
        result = plan(frames, cameras, shots=shots, **options)
        self.assertEqual([signature(p) for p in result["plans"]], [[("west", 10), ("east", 24)]])
        shots[0]["end"] = 6
        conflict = plan(frames, cameras, shots=shots, **options)
        self.assertFalse(conflict["plans"])
        self.assertIn("beat", conflict["failure"])
        front = plan(frames, {"front": cameras["front"]}, **options)
        self.assertFalse(front["plans"])
        self.assertIn("blocked", front["rejected"][0]["reason"])
        self.assertEqual(front["rejected"][0]["frame"], 3)

    def test_product_same_pixel_different_depth(self):
        kw = {
            "cameras": {"display": FRONT},
            "aspect": 1,
            "focus": ["dial"],
            "bodies": [("stand", "stand", 0.1)],
            "beats": [{"frame": 0, "points": ["dial"]}],
        }
        for depth, ok in [(-1, True), (2, False), (5, True)]:
            frame = {"dial": [0, 0, 0], "stand": [0, 0, depth]}
            self.assertEqual(bool(plan([frame], **kw)["plans"]), ok)
        kw["beats"] = []
        frame["stand"] = [0, 0, 2]
        best = plan([frame], **kw)["plans"][0]
        self.assertGreater(best["shots"][0]["costs"]["occlusion"], 0)

    def test_window_covers_motion_and_margin(self):
        frames = [{"pin": [x, 0, 0]} for x in (3.9, 0, 0)]
        kw = {"cameras": {"demo": FRONT}, "aspect": 1, "focus": ["pin"]}
        beat = {"frame": 1, "points": ["pin"], "radius": 0.1}
        self.assertTrue(plan(frames, **kw, beats=[beat])["plans"])
        bad = plan(frames, **kw, beats=[dict(beat, before=1)])
        self.assertIn("margin", bad["rejected"][0]["reason"])
        for p in [[4.1, 0, 0], [0, 0, 5]]:
            self.assertFalse(plan([{"pin": p}], **kw)["plans"])

    def test_axis_cut_and_actor_swap(self):
        frames = [{"a": [-x, 0, 0], "b": [x, 0, 0]} for x in (1, -1)]
        cameras = {
            "first": FRONT,
            "reverse": dict(FRONT, eye=[0, 0, -4]),
            "near": dict(FRONT, eye=[0, 0, 3]),
        }
        shots = [{"end": 1, "cameras": ["first"]}, {"end": 2, "cameras": ["near", "reverse"]}]
        best, alt = plan(frames, cameras, 1, focus=["a", "b"], axis=["a", "b"], shots=shots, size=0.25)[
            "plans"
        ]
        self.assertEqual(best["shots"][1]["costs"]["crossing"], 0)
        self.assertGreater(alt["shots"][1]["costs"]["crossing"], 0)
        self.assertEqual(best["shots"][1]["name"], "near")

    def test_size_can_change_lens(self):
        frames = [{"top": [0, 1, 0], "base": [0, -1, 0]}]
        cameras = {"wide": FRONT, "tight": dict(FRONT, fov=45)}
        for target, name in [(0.25, "wide"), (0.6, "tight")]:
            best = plan(frames, cameras, 1, focus=["top", "base"], size=target)["plans"][0]
            self.assertEqual(signature(best), [(name, 1)])

    def test_end_on_overlap_and_parallel_capsule(self):
        frame = {"a": [-1, 0, 0], "b": [1, 0, 0], "mark": [0, 0, 0]}
        cams = {"end": dict(FRONT, eye=[4, 0, 0]), "front": FRONT}
        best, alt = plan([frame], cams, 1, focus=["mark"], axis=["a", "b"])["plans"]
        self.assertEqual(signature(best), [("front", 1)])
        self.assertEqual(alt["shots"][0]["costs"]["overlap"], 1)
        frame.update(near=[0.05, 0, 2], far=[0.05, 0, 1])
        result = plan(
            [frame],
            cams,
            1,
            focus=["mark"],
            bodies=[("near", "far", 0.1)],
            beats=[{"frame": 0, "points": ["mark"]}],
        )
        self.assertEqual(signature(result["plans"][0]), [("end", 1)])

    def test_protected_window_blocks_locally_better_cut(self):
        frames = [{"x": [x, 0, 0]} for x in [-1, -1, 1, 1]]
        cams = {str(x): dict(FRONT, eye=[x, 0, 4], look=[x, 0, 0]) for x in (-1, 1)}
        options = {"focus": ["x"], "cut_cost": 0}
        free = plan(frames, cams, 1, **options)
        self.assertEqual(signature(free["plans"][0]), [("-1", 2), ("1", 4)])
        protected = plan(
            frames, cams, 1, **options, beats=[{"frame": 1, "before": 1, "after": 2, "points": ["x"]}]
        )
        self.assertEqual([len(p["shots"]) for p in protected["plans"]], [1, 1])

    def test_global_two_best_against_enumeration(self):
        # Axis-aligned cameras with one marker well inside the soft margins.
        xs = [-1, -0.85, 0.6, -0.2, 0.9, 1, 1]
        frames = [{"token": [x, 0, 0]} for x in xs]
        cams = {str(x): dict(FRONT, eye=[x, 0, 4], look=[x, 0, 0]) for x in (-1, 0, 1)}
        expected = []
        for seq in product(cams, repeat=len(xs)):
            cuts = [i for i in range(1, len(xs)) if seq[i] != seq[i - 1]]
            bounds = [0, *cuts, len(xs)]
            if any(b - a < 2 for a, b in pairwise(bounds)):
                continue
            offsets = [(x - int(k)) / 8 for x, k in zip(xs, seq)]
            cost = sum(map(abs, offsets)) + sum(0.15 + abs(offsets[i] - offsets[i - 1]) for i in cuts)
            expected.append((cost, [(seq[a], b) for a, b in pairwise(bounds)]))
        self.assertEqual(len(expected), 63)
        plans = plan(frames, cams, 1, focus=["token"], min_frames=2, cut_cost=0.15)["plans"]
        self.assertEqual(len(plans), 2)
        for edit, (cost, shots) in zip(plans, sorted(expected)):
            self.assertAlmostEqual(edit["cost"], cost)
            self.assertEqual(signature(edit), shots)

    def test_schema_and_minimum(self):
        frames = [{"x": [0, 0, 0]}] * 2
        kwargs = {"cameras": {"cam": FRONT}, "aspect": 1, "focus": ["x"]}
        self.assertFalse(plan(frames, **kwargs, min_frames=3)["plans"])
        for change in [
            {"beats": [{"frame": 1, "points": ["x"], "after": 1}]},
            {"shots": [{"end": 1}]},
            {"bodies": [("x", "y", 0.1)]},
            {"min_frames": 0},
            {"shots": [{"end": 2, "cameras": ["bad"]}]},
        ]:
            with self.assertRaises(ValueError):
                plan(frames, **kwargs, **change)


if __name__ == "__main__":
    unittest.main()
