"""Original two-link calibration rigs. All distances are world metres."""

import math
import random
import unittest

if __package__:
    from .pair_motion import Limb, solve_contact, solve_limb
else:
    from pair_motion import Limb, solve_contact, solve_limb


ORIGIN = (0, 0, 0)
UP = (0, 1, 0)


def marker(limb, pose):
    return tuple(x + y for x, y in zip(pose.end, limb.offset))


def aim(limb, target):
    return solve_limb(limb.root, target, limb.pole, limb.upper, limb.lower)


def block():
    """Two moving shoulders, a yielding block and a counterpush at 24 fps."""
    previous = None
    for f in range(15):
        x = .09 * math.sin(math.pi * f / 14) ** 2
        target = (x, 1.30, 0)
        a = Limb((-.55 + .002*f, 1.45, .08), (-.5, .9, .4), .36, .34, (.04, 0, 0))
        b = Limb((.55 + .001*f, 1.45, -.08), (.5, .9, -.4), .36, .34, (-.04, 0, 0))
        # Independently keyed wrists miss, cross and drift together in depth.
        raw_a = aim(a, (x - .07 + .004*f, 1.30, .003*f))
        raw_b = aim(b, (x + .07 - .004*f, 1.30, .003*f))
        previous = solve_contact(a, b, target, previous=previous)
        yield a, b, target, raw_a, raw_b, previous


def sweep():
    """Include roundoff on both sides of internal and external tangencies."""
    rng = random.Random(731)
    for _ in range(10500):
        u, v, s, t = [rng.randint(1, 50)/100 for _ in range(4)]
        x = rng.choice([abs(u-v)-s-t, abs(s-t)-u-v, u+v+s+t, 0, rng.randint(1, 150)/100])
        a = Limb(ORIGIN, UP, u, v)
        b = Limb((x, 0, 0), (0, -1, 0), s, t)
        yield a, b, solve_contact(a, b, (.2, .64, .48))


def bone_error(limb, pose):
    return max(abs(math.dist(limb.root, pose.joint) - limb.upper),
               abs(math.dist(pose.joint, pose.end) - limb.lower))


class LimbTests(unittest.TestCase):
    def test_world_pole_and_asymmetric_triangle(self):
        joint, end = solve_limb((3, 2, -1), (3, 2, 3), (3, -4, 7), 3, 5)
        self.assertEqual(end, (3, 2, 3))
        self.assertEqual(joint, (3, -1, -1))

    def test_limits_and_zero_distance(self):
        for u, v in [(.4, .4), (.5, .25), (.25, .5)]:
            for d in [0, 1e-12, .01, abs(u-v), .54, u+v-1e-12, u+v, 4]:
                limb = Limb(ORIGIN, UP, u, v)
                pose = aim(limb, (d, 0, 0))
                self.assertAlmostEqual(math.hypot(*pose.end), min(u+v, max(abs(u-v), d)))
                self.assertLess(bone_error(limb, pose), 1e-12)
                if not d:
                    self.assertEqual(pose.joint, (0, u, 0))

    def test_collapsed_pole_and_collinear_diagonal(self):
        for pole in [ORIGIN, (1, 2, 3), (1, 2, 3 + 1e-13)]:
            limb = Limb(ORIGIN, pole, .31, .29)
            pose = aim(limb, (.1, .2, .3))
            self.assertEqual(pose, aim(limb, (.1, .2, .3)))
            self.assertLess(bone_error(limb, pose), 1e-12)

    def test_out_of_reach_without_scaling_links(self):
        # Reproduce the midpoint bend floor used by the episode-local rig.
        length, distance = .35, .8
        height = math.sqrt(max(.0005, length**2 - (distance/2)**2))
        self.assertAlmostEqual(math.hypot(distance/2, height), .40062451248020264)
        joint, end = solve_limb(ORIGIN, (distance, 0, 0), UP, length, length)
        self.assertEqual(joint, (.35, 0, 0))
        self.assertEqual(end, (.7, 0, 0))

    def test_invalid_inputs(self):
        for bad in [None, (0, 0), (0, 1, math.nan), (True, 1, 2), (0, 0, math.inf)]:
            with self.assertRaises(ValueError):
                solve_limb(ORIGIN, bad, UP, 1, 1)
            with self.assertRaises(ValueError):
                Limb(ORIGIN, UP, 1, 1, bad)
        for bad in [0, -1, True, math.inf, math.nan, "0.5"]:
            with self.assertRaises(ValueError):
                solve_limb(ORIGIN, UP, UP, 1, bad)


class ContactTests(unittest.TestCase):
    def check_pair(self, a, b, result):
        for limb, pose in [(a, result.a), (b, result.b)]:
            self.assertLess(bone_error(limb, pose), 1e-12)
            if result.point is not None:
                self.assertLess(math.dist(marker(limb, pose), result.point), 1e-12)
        self.assertAlmostEqual(math.dist(marker(a, result.a), marker(b, result.b)),
                               result.gap, places=12)

    def test_independent_clamps_miss_but_both_can_touch(self):
        a = Limb(ORIGIN, UP, .35, .35)
        b = Limb((1.2, 0, 0), UP, .35, .35)
        target = (.6, .64, .48)
        self.assertAlmostEqual(math.dist(aim(a, target).end, aim(b, target).end), .36)
        result = solve_contact(a, b, target)
        self.check_pair(a, b, result)
        h = math.sqrt(.7**2 - .6**2)
        self.assertLess(math.dist(result.point, (.6, .8*h, .6*h)), 1e-12)
        self.assertAlmostEqual(math.dist(result.point, target), .8-h)
        self.assertEqual(result.a.end, result.b.end)

    def test_single_bound_and_inner_intersection(self):
        a = Limb(ORIGIN, UP, .75, .25)
        b = Limb((.6, 0, 0), UP, .75, .25)
        self.assertEqual(solve_contact(a, b, (0, -.1, 0)).point, (0, -.5, 0))
        mixed = solve_contact(a, b, (-.1, 0, 0))
        self.assertAlmostEqual(mixed.point[0], -.325)
        self.assertAlmostEqual(math.dist(a.root, mixed.point), .5)
        self.assertAlmostEqual(math.dist(b.root, mixed.point), 1)
        result = solve_contact(a, b, (.3, 0, .01))
        self.assertLess(math.dist(result.point, (.3, 0, .4)), 1e-12)
        tied = solve_contact(a, b, (.3, 0, 0), previous=result)
        self.assertEqual(tied.point, result.point)
        self.check_pair(a, b, tied)

    def test_touch_and_miss_including_nested_and_concentric(self):
        a = Limb(ORIGIN, UP, .75, .25)
        for d, gap in [(1.25, 0), (1.25+1e-10, 1e-10), (1.5, .25),
                       (.25, 0), (.125, .125), (0, .25)]:
            b = Limb((d, 0, 0), UP, .125, .125)
            for first, second in [(a, b), (b, a)]:
                result = solve_contact(first, second, (0, .6, .2))
                self.assertEqual(result.point is None, gap > 0)
                self.assertAlmostEqual(result.gap, gap, places=13)
                self.check_pair(first, second, result)
        c = Limb(ORIGIN, UP, .375, .375)
        self.assertEqual(solve_contact(a, c, (0, 0, .1)).point, (0, 0, .5))

    def test_offset_can_make_contact_impossible(self):
        a = Limb(ORIGIN, UP, .25, .25, (-.05, 0, 0))
        b = Limb((1, 0, 0), UP, .25, .25, (.05, 0, 0))
        result = solve_contact(a, b, (.5, 0, 0))
        self.assertIsNone(result.point)
        self.assertAlmostEqual(result.gap, .1)
        self.check_pair(a, b, result)

    def test_rotated_handoff_preserves_grips_and_order_independence(self):
        # Known boundary optimum with perpendicular unit vectors n and t.
        n, t = (2/3, -2/3, 1/3), (1/3, 2/3, 2/3)
        a = Limb((1, 2, 3), UP, .3, .2, (.1, -.1, .2))
        center = (1.1, 1.9, 3.2)
        offset = (-.1, .1, -.2)
        root = tuple(c + .8*x - o for c, x, o in zip(center, n, offset))
        b = Limb(root, UP, .25, .25, offset)
        target = tuple(c + .4*x + y for c, x, y in zip(center, n, t))
        expected = tuple(c + .4*x + .3*y for c, x, y in zip(center, n, t))
        for first, second in [(a, b), (b, a)]:
            result = solve_contact(first, second, target)
            self.check_pair(first, second, result)
            self.assertLess(math.dist(result.point, expected), 1e-12)

    def test_previous_bend_survives_crossing_and_full_extension(self):
        b = Limb((1.2, 0, 0), UP, .5, .5)
        for middle in [.6, 1.0]:
            previous = None
            for f, y in enumerate([-.01, 0, .01]):
                a = Limb(ORIGIN, (1, y, 0), .5, .5)
                target = (middle if f == 1 else .6, 0, 0)
                previous = solve_contact(a, b, target, previous=previous)
                self.check_pair(a, b, previous)
                self.assertAlmostEqual(previous.a.joint[1], 0 if target[0] == 1 else -.4)
            self.assertAlmostEqual(math.dist(previous.a.joint, aim(a, target).joint), .8)

    def test_moving_block(self):
        poses = list(block())
        before = []
        after = []
        for a, b, target, raw_a, raw_b, result in poses:
            self.check_pair(a, b, result)
            self.assertEqual(result.point, target)
            self.assertAlmostEqual(math.dist(result.a.end, result.b.end), .08)
            before.append(marker(b, raw_b)[0] - marker(a, raw_a)[0])
            after.append(marker(b, result.b)[0] - marker(a, result.a)[0])
        self.assertAlmostEqual(max(before), .06)
        self.assertAlmostEqual(min(before), -.052)
        self.assertLess(max(map(abs, after)), 1e-12)
        self.assertAlmostEqual(poses[-1][3].end[2] - poses[0][3].end[2], .042)
        self.assertEqual(poses[7][-1].point, (.09, 1.3, 0))
        self.assertEqual(poses[-1][-1].a.end[2], 0)
        for first, second in zip(poses, poses[1:]):
            for p, q in [(first[-1].a, second[-1].a), (first[-1].b, second[-1].b)]:
                self.assertLess(math.dist(p.joint, q.joint), .03)

    def test_boundary_sweep(self):
        for a, b, result in sweep():
            self.check_pair(a, b, result)
            d = math.dist(a.root, b.root)
            gap = max(0, d-a.upper-a.lower-b.upper-b.lower,
                      abs(a.upper-a.lower)-d-b.upper-b.lower,
                      abs(b.upper-b.lower)-d-a.upper-a.lower)
            self.assertAlmostEqual(result.gap, gap, places=12)


if __name__ == "__main__":
    unittest.main()
