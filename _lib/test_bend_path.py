"""Numerical regressions only. The integration test uses the installed staging rig."""

import copy
import json
import unittest
from importlib.util import find_spec
from math import cos, dist, hypot, radians, sin
from pathlib import Path

if __package__:
    from .bend_path import relax
else:
    from bend_path import relax


def _step(rows, key, i):
    return dist(rows[i-1][key], rows[i][key])


def _peak(rows, key, start, end):
    return max(_step(rows, key, i) for i in range(start+1, end))


def _rms_second_difference(rows, key):
    points = [row[key] for row in rows]
    return (sum((x-2*y+z)**2 for a, b, c in zip(points, points[1:], points[2:])
                for x, y, z in zip(a, b, c)) / (len(points)-2))**.5


def _arm(e, w=(.42, 0., 0.)):
    return {'a.RShoulder': (0., 0., 0.), 'a.RElbow': e, 'a.RWrist': w}


class BendPathTest(unittest.TestCase):
    def solve(self, rows, actors=None, fps=24):
        original = copy.deepcopy(rows)
        args = actors or {'a': {}}, fps
        report = relax(rows, *args)
        json.dumps(report, allow_nan=False)
        repeat = copy.deepcopy(original)
        self.assertEqual(relax(repeat, *args), report)
        self.assertEqual(repeat, rows)
        for a, b in zip(original, rows, strict=True):
            self.assertEqual(a.keys(), b.keys())
            for k in a:
                if k.endswith(('.RElbow', '.LElbow')):
                    for end in ('Shoulder', 'Wrist'):
                        p = a[k[:-5]+end]
                        self.assertAlmostEqual(dist(a[k], p), dist(b[k], p), delta=1e-12)
                else:
                    self.assertEqual(a[k], b[k])
        return report

    @unittest.skipUnless(find_spec('stage_pose'), 'requires the staging rig and parry.json')
    def test_parry(self):
        import stage_pose
        path = Path(stage_pose.__file__).resolve().parents[1] / 'docs/staging/parry.json'
        scene = json.loads(path.read_text(encoding='utf8'))
        frames, before, _, _ = stage_pose.pose(scene)
        untouched = copy.deepcopy(before)
        for rows in (frames, before):
            self.assertEqual(before, untouched)
            key = 'jade.RElbow'
            self.assertAlmostEqual(_step(rows, key, 54), .216, delta=.002)
            self.assertLess(_step(rows, 'jade.RShoulder', 54), .008)
            self.assertLess(_step(rows, 'jade.RWrist', 54), .030)
            rms = _rms_second_difference(rows, key)
            report = self.solve(rows, scene['actors'], scene['fps'])
            self.assertFalse(any(v['blocked'] for v in report.values()))
            self.assertLess(_step(rows, key, 54), .065)
            self.assertLess(_peak(rows, key, 49, 62), .10)
            self.assertLess(report['jade.R']['peak_after_m'], .18)
            self.assertLess(_rms_second_difference(rows, key), .6*rms)

    def test_fast_gesture(self):
        # A deliberate three-frame raise and return, including a direction reversal.
        rows = [_arm((.21, .23*cos(radians(a)), .23*sin(radians(a))))
                for a in (0, 0, 30, 60, 90, 60, 30, 0, 0)]
        self.assertGreater(_peak(rows, 'a.RElbow', 0, len(rows)), .11)
        self.assertEqual(self.solve(rows)['a.R']['max_change_m'], 0.)

    def test_raw_switch(self):
        rows = [_arm([.21, 0., z]) for z in (.2, .2, -.2, .2, .2)]
        raw = copy.deepcopy(rows)
        self.assertEqual(relax(rows, {'a': {}}, 48, enabled=False), {})
        self.assertEqual(rows, raw)
        self.assertLess(self.solve(rows, fps=48)['a.R']['peak_after_m'], .01)
        self.assertIsInstance(rows[2]['a.RElbow'], list)

    def test_pole_crossings(self):
        # A wrist oscillates across the x-axis. The projected pole reverses.
        for radius in (.23, .0025):
            rows = []
            for sign in [1]*6 + [-1, 1, -1, 1, -1] + [1]*6:
                t = sign*.0005
                e = (.21*cos(t)+sign*radius*sin(t), 0., .21*sin(t)-sign*radius*cos(t))
                row = _arm(e, (.42*cos(t), 0., .42*sin(t)))
                row['prop.pass'] = (.4, .1, .1)
                rows.append(row)
            report = self.solve(rows)['a.R']
            self.assertGreater(report['peak_before_m'], 1.8*radius)
            self.assertLess(report['peak_after_m'], .001)

    def test_torso(self):
        # Swivelling across the spine would give a shorter but invalid path.
        rows = [_arm((x, -.2, 0.), (0., -.4, 0.)) |
                {'a.Hip': (-.18, -.5, 0.), 'a.Neck': (-.18, .05, 0.)}
                for x in (.22, .22, -.22, -.22, .22, .22)]
        self.assertFalse(self.solve(rows)['a.R']['blocked'])
        for row in rows:
            x, _, z = row['a.RElbow']
            self.assertGreaterEqual(x+.18, 0.)
            self.assertGreaterEqual(hypot(x+.18, z), .15)
            self.assertGreaterEqual(hypot(x/2+.18, z/2), .15)

    def test_singular(self):
        rows = [_arm((.21, 0., 0.)), _arm((.21, 0., 0.), (0., 0., 0.)),
                _arm((.21, 1e-12, 0.))]
        self.assertEqual(self.solve(rows)['a.R']['max_change_m'], 0.)
        rows[0].update({'a.Hip': (.21, -.5, 0.), 'a.Neck': (.21, .05, 0.)})
        self.assertEqual(self.solve(rows[:1])['a.R']['blocked'], [0])
        self.assertEqual(relax([], {}, 24), {})
        with self.assertRaises(ValueError):
            relax(rows, {}, 0)


if __name__ == '__main__':
    unittest.main()
