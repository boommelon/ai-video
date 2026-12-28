"""Original COCO18 calibration figures. No detector, media or I/O."""
from copy import deepcopy
import json
import unittest

if __package__:
    from .pose_compare import compare
else:
    from pose_compare import compare


HIT = dict(id="block", frame=6, a=[0, 4], b=[1, 5])
TAP = dict(id="tap", frame=1, a=[0, 4], b=[1, 7])


def figure(x):
    offsets = [(0, .2), (0, .3), (.05, .3), (.10, .35), (.15, .3),
               (-.05, .3), (-.09, .4), (-.08, .5), (.04, .55), (.06, .73),
               (.07, .9), (-.04, .55), (-.06, .73), (-.07, .9),
               (.02, .19), (-.02, .19), (.04, .2), (-.04, .2)]
    return [[x + dx, y, 1.] for dx, y in offsets]


def pair(x=.4, y=.6, reach=.10, height=0., strike=0.):
    a, b = figure(x), figure(y)
    for person, offset in ((a, -height / 2), (b, height / 2)):
        for j, point in enumerate(person):
            point[1] += offset
            if j >= 14:
                point[2] = 0
    b[8][0] += .02
    b[11][0] -= .02
    for person, center in ((a, x), (b, y)):
        person[4], person[7] = [center + reach, .3, 1], [center - reach, .3, 1]
    a[4][0] += strike
    return [a, b]


def shot(strike=0, reaction=0):
    frames = []
    for t in range(15):
        a = figure(.8)
        a[4][0] += {4: .03, 5: .09, 6: .15, 7: .08, 8: .03}.get(t-strike, 0)
        b = figure(1.15 + {7: .05, 8: .08, 9: .06, 10: .02}.get(t-reaction, 0))
        frames.append([a, b])
    return frames


class ComparisonTests(unittest.TestCase):
    def test_reordered_and_delayed(self):
        for lag in range(-3, 4):
            with self.subTest(lag=lag):
                obs = shot(lag, lag)
                for people in obs[::2]:
                    people.reverse()
                before = deepcopy(obs)
                out = compare(shot(), obs, events=[HIT])
                self.assertEqual(obs, before)
                json.dumps(out, allow_nan=False)
                self.assertEqual(out["timing"]["lag"], lag)
                event = out["events"][0]
                self.assertEqual(event["relative_lag"], 0)
                self.assertEqual(event["shared_lag"], lag)
                self.assertAlmostEqual(event["window"][2]["observed_gap"], 0)
                for row in out["frames"]:
                    t = row["frame"] + lag
                    if 0 <= t < len(obs):
                        self.assertEqual(row["mapping"], [0, 1] if t % 2 else [1, 0])
                    else:
                        self.assertEqual(row["mapping"], [None, None])

    def test_early_and_late_reaction(self):
        for delay in (-2, 2):
            result = compare(shot(), shot(reaction=delay), events=[HIT])
            event = result["events"][0]
            self.assertEqual(result["timing"]["reason"], "conflicting_motion")
            self.assertEqual(result["applied_lag"], 0)
            self.assertEqual(event["timing_a"]["lag"], 0)
            self.assertEqual(event["timing_b"]["lag"], delay)
            self.assertEqual(event["relative_lag"], delay)
            self.assertIsNone(event["shared_lag"])
            self.assertAlmostEqual(event["original"]["observed_gap"], .08 if delay < 0 else 0)

    def test_one_frame_miss_vs_shared_translation(self):
        obs = shot()
        for person in obs[5]:
            for p in person:
                p[0] += .07
        obs[6][0][4][1] += .12
        out = compare(shot(), obs, events=[HIT])
        window = out["events"][0]["window"]
        self.assertAlmostEqual(window[1]["translation"][0], .07)
        self.assertAlmostEqual(window[1]["residual"], 0)
        self.assertAlmostEqual(window[2]["relative_delta"][1], -.12)
        self.assertAlmostEqual(window[2]["residual"], .06)
        self.assertAlmostEqual(window[3]["residual"], 0)
        arm = out["frames"][6]["people"][0]
        self.assertAlmostEqual(arm["right"]["degrees"], 25.64100582)
        self.assertAlmostEqual(arm["mean_error"], .12 / 18)
        self.assertEqual(arm["worst"]["joint"], 4)

    def test_missing_frame_and_weak_wrist(self):
        obs = shot()
        obs[3] = []
        obs[6][0][4] = [8., 9., .1]
        out = compare(shot(), obs, events=[HIT])
        self.assertEqual(out["timing"]["lag"], 0)
        self.assertEqual(out["frames"][3]["reason"], "missing_frame")
        event = out["events"][0]
        self.assertEqual(event["original"]["unknown"], "observed_a")
        self.assertNotIn("observed_gap", event["window"][2])
        self.assertIsNone(event["timing_a"]["lag"])
        self.assertEqual(event["timing_b"]["lag"], 0)
        self.assertIsNone(event["relative_lag"])
        person = out["frames"][6]["people"][0]
        self.assertNotIn(4, person["joints"])
        self.assertIsNone(person["right"])
        self.assertAlmostEqual(person["left"]["degrees"], 0)

    def test_missing_person_and_truncation(self):
        obs = shot()[:8]
        obs[6] = obs[6][1:]
        out = compare(shot(), obs, events=[HIT], max_lag=0)
        self.assertEqual(out["frames"][6]["mapping"], [None, 0])
        self.assertEqual(out["frames"][8]["reason"], "missing_frame")
        self.assertIsNone(out["events"][0]["relative_lag"])
        for empty in ([], [[]] * 15):
            out = compare(shot(), empty, events=[HIT])
            json.dumps(out, allow_nan=False)
            self.assertIsNone(out["timing"]["lag"])
            self.assertIsNone(out["frames"][0]["people"][0]["mean_error"])

    def test_outlier_cannot_displace_the_only_matching_person(self):
        obs = shot()
        obs[6][1] = figure(.6)
        out = compare(shot(), obs, events=[HIT])
        self.assertEqual(out["frames"][6]["mapping"], [0, None])
        self.assertEqual(out["events"][0]["original"]["unknown"], "observed_b")

    def test_false_detection_cannot_force_a_full_assignment(self):
        ref = pair()
        fake = pair(.2)[0]
        for seen in (ref[:1], [ref[0], fake], [fake, ref[0]]):
            with self.subTest(count=len(seen), reversed=seen[0] is fake):
                out = compare([ref]*3, [ref, seen, ref], events=[TAP])
                self.assertEqual(out["frames"][1]["mapping"], [seen.index(ref[0]), None])
                event = out["events"][0]
                self.assertEqual(event["original"]["unknown"], "observed_b")
                self.assertNotIn("observed_gap", event["window"][1])
        single = compare([ref], [[ref[0], fake]])
        self.assertEqual(single["frames"][0]["mapping"], [None, None])

    def test_both_people_translate_with_changing_detection_order(self):
        shifts = [.08, .12, .16, .20, .20]
        obs = [pair(.4-d, .6-d) for d in shifts]
        for people in obs[::2]:
            people.reverse()
        result = compare([pair()]*len(obs), obs, events=[dict(TAP, frame=3)])
        for t, row in enumerate(result["frames"]):
            self.assertEqual(row["mapping"], [0, 1] if t % 2 else [1, 0])
        sample = result["events"][0]["original"]
        self.assertAlmostEqual(sample["translation"][0], -.20)
        self.assertAlmostEqual(sample["residual"], 0.)

    def test_reference_occlusion_at_contact(self):
        ref = shot()
        ref[6][0][4][2] = 0
        event = compare(ref, shot(), events=[HIT])["events"][0]
        self.assertEqual(event["original"]["unknown"], "reference_a")
        self.assertIsNone(event["timing_a"]["lag"])
        self.assertIsNone(event["relative_lag"])
        self.assertEqual(event["timing_b"]["lag"], 0)

    def test_many_joints_cannot_replace_temporal_support(self):
        frames = [[figure(x)] for x in (.7, .8, .7)]
        self.assertIsNone(compare(frames, frames)["timing"]["lag"])
        out = compare(shot(), shot(), events=[HIT], max_lag=0)
        self.assertIsNone(out["timing"]["lag"])
        self.assertIsNone(out["events"][0]["relative_lag"])
        self.assertAlmostEqual(out["events"][0]["original"]["observed_gap"], 0)

    def test_ambiguous_torsos_and_crossing(self):
        pair = [figure(.4), figure(.8)]
        for seen in ([figure(.6)], [figure(.5), figure(.51)], pair[::-1]):
            ref = [pair, pair[::-1]] if seen == pair[::-1] else [pair, pair]
            row = compare(ref, [pair, seen])["frames"][1]
            self.assertEqual(row["reason"], "ambiguous")
            self.assertEqual(row["mapping"], [None, None])

    def test_do_not_assign_a_wrist_during_an_early_crossover(self):
        ref = [[figure(x),figure(1-x)] for x in (.32,.44,.56,.68)]
        obs = [[figure(x),figure(1-x)] for x in (.44,.56,.68,.8)]
        for a,b in obs:
            b[4][1] += .12
        result = compare(ref, obs, events=[dict(HIT, frame=1)])
        self.assertEqual(result["frames"][1]["reason"], "ambiguous")
        self.assertIsNotNone(result["events"][0]["original"]["unknown"])

    def test_offset_crossing_with_a_missing_detection(self):
        path = [pair(x, 1-x, .06, .07) for x in (.38,.44,.5,.56,.62,.68,.74)]
        obs = [path[2][:1]] + path[3:]
        for order in (1, -1):
            out = compare(path[:5], [f[::order] for f in obs], events=[TAP])
            self.assertEqual(out["frames"][1]["reason"], "ambiguous")
            self.assertEqual(out["frames"][1]["mapping"], [None, None])
            event = out["events"][0]
            for sample in (event["original"], event["window"][1]):
                self.assertIsNotNone(sample["unknown"])
                self.assertNotIn("observed_gap", sample)
            self.assertIsNone(event["shared_lag"])

    def test_separated_pass_and_different_statures(self):
        far = [pair(x, 1-x, height=.32) for x in (.29,.5,.71)]
        close = [pair(.4, .49) for _ in range(3)]
        for _, shorter in close:
            for point in shorter:
                point[1] = .9 + (point[1] - .9) * .84
        for ref in (far, close):
            out = compare(ref, [ref[0], ref[1][::-1], ref[2]], events=[TAP])
            self.assertEqual(out["frames"][1]["mapping"], [1, 0])
            self.assertAlmostEqual(out["events"][0]["original"]["residual"], 0.)

    def test_short_near_tie_vetoes_sync_until_a_fifth_frame(self):
        def hit(xs):
            return [pair(y=.736-y, strike=x) for x, y in zip(xs, [0,.01,.03,.04,.04])]
        ref = hit([0,.036,.066,.096,.096])
        obs = hit([-.036,0,.036,.066,.096])
        tap = dict(TAP, frame=3)
        short = compare(ref[:4], obs[:4], events=[tap])
        self.assertEqual(short["timing"]["role_lags"], [None, 0])
        self.assertIsNone(short["timing"]["lag"])
        self.assertEqual(short["applied_lag"], 0)
        event = short["events"][0]
        self.assertIsNone(event["relative_lag"])
        self.assertIsNone(event["shared_lag"])
        self.assertAlmostEqual(event["original"]["observed_gap"], .03)
        full = compare(ref, obs, events=[tap])
        self.assertEqual(full["timing"]["role_lags"], [1, 0])
        self.assertEqual(full["timing"]["reason"], "conflicting_motion")
        self.assertEqual(full["events"][0]["relative_lag"], -1)

    def test_one_matching_interval_cannot_veto_sync(self):
        ref = [pair(strike=x) for x in (0,.03,.09,.12)]
        event = compare(ref, ref, events=[TAP])["events"][0]
        self.assertEqual(event["timing_a"]["lag"], 0)

    def test_short_clean_overlap_cannot_certify_sync(self):
        def sequence(values):
            result = []
            for value in values:
                pose = figure(.4)
                pose[4][0] += value
                result.append([pose,figure(.68)])
            return result
        ref = sequence([0,.01,.04,.08,.09])
        obs = sequence([0,0,.01,.04,.08])
        short = compare(ref[:4],obs[:4],events=[dict(HIT,frame=2)])
        self.assertIsNone(short["timing"]["lag"])
        self.assertIsNone(short["events"][0]["timing_a"]["lag"])
        self.assertEqual(compare(ref,obs)["timing"]["lag"], 1)

    def test_stationary_periodic_or_constant_velocity(self):
        for series in ([0] * 15, [0, .07] * 10, [t * .01 for t in range(15)]):
            frames = [[figure(.7 + x)] for x in series]
            out = compare(frames, frames)
            self.assertIsNone(out["timing"]["lag"])
            self.assertEqual(out["applied_lag"], 0)

    def test_single_role_weight_and_degenerate_arm(self):
        ref = [[figure(1.1)]]
        obs = deepcopy(ref)
        obs[0][0][4] = [1.15, .3, .5]
        out = compare(ref, obs)
        person = out["frames"][0]["people"][0]
        self.assertAlmostEqual(person["mean_error"], .05 / 17.5)
        self.assertIsNone(person["right"]["degrees"])
        self.assertEqual(person["right"]["confidence"], .5)

    def test_invalid_inputs(self):
        for person in (figure(0)[:-1], [[1, 1, 1.1]] * 18, [[float("nan"), 0, 0]] * 18):
            with self.assertRaises(ValueError):
                compare(shot(), [[person]])
        for kwargs in (dict(max_lag=-1), dict(events=[dict(HIT, frame=-1)]),
                       dict(events=[dict(HIT, b=[0, -1])])):
            with self.assertRaises(ValueError):
                compare(shot(), shot(), **kwargs)
