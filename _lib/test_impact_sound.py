"""In-memory calibration with geometric contacts and synthetic impulses only."""
from fractions import Fraction
import json
import unittest

import numpy as np

if __package__:
    from .contact_mix import mix
    from .impact_sound import dry_stems, render
else:
    from contact_mix import mix
    from impact_sound import dry_stems, render


def event(**changes):
    return dict(dict(id="rod", frame=6, kind="hit", speed=6., material="wood",
                     pan=0., duration_frames=1), **changes)


def measure(**changes):
    """Half-second window from F6, left channel, 24 fps at 48 kHz."""
    pcm, _ = render([event(**changes)], 24, 24)
    x = pcm[12000:36000, 0]
    power = abs(np.fft.rfft(x))**2
    return dict(peak_delay=int(np.argmax(abs(x))), rms=float(np.sqrt(np.mean(x*x))),
                centroid_hz=float(np.average(np.fft.rfftfreq(len(x), 1/48000), weights=power)),
                late_pct=float(100 * np.sum(x[3840:]**2) / np.sum(x*x)))


class ImpactTests(unittest.TestCase):
    def test_miss_separation_and_silence(self):
        for events in ([], [event(kind="miss", speed=20)], [event(normal_speed=-2)]):
            pcm, r = render(events, 24, 24)
            self.assertEqual(pcm.shape, (48000, 2))
            self.assertEqual(pcm.dtype.kind, "f")
            self.assertFalse(pcm.any())
            self.assertEqual((r["gain"], r["anchors"], r["stems"]), (1, [], []))
            json.dumps(r, allow_nan=False)

    def test_grazing_contact_and_head_on_at_same_relative_speed(self):
        # Approach along a surface normal, then at an angle, then parallel.
        energies = []
        for normal in (5., 3., 0.):
            cues, bank = dry_stems([event(speed=5, normal_speed=normal)], 24, 24)
            layers = {c["source"]: bank[c["kind"]] for c in cues}
            energies.append([np.sum(layers.get(k, 0.)**2) for k in ("impact", "friction")])
        self.assertGreater(energies[0][0], energies[1][0])
        self.assertGreater(energies[1][0], energies[2][0])
        self.assertEqual((energies[0][1], energies[2][0]), (0, 0))
        self.assertGreater(min(energies[1][1], energies[2][1]), 0)
        _, r = render([event(speed=5, normal_speed=3)], 24, 24)
        self.assertAlmostEqual(r["events"][0]["slip_speed"], 4.)

    def test_one_hold_not_fifteen_strikes(self):
        rows = [event(id="guard", frame=f, kind="block") for f in range(108, 123)]
        # Naively mapping each observed frame to a new contact ordinal repeats the attack.
        cues = [dict(object="guard", ordinal=i, frame=e["frame"], kind="pulse",
                     pan=-1., gain=1., audible=True, source="test") for i, e in enumerate(rows)]
        baseline, _ = mix(np.zeros((264000, 2)), cues, {"pulse": np.ones(1)}, fps=24, sr=48000)
        self.assertEqual(np.count_nonzero(baseline), 15)
        pcm, r = render(rows[::-1], 132, 24)
        self.assertEqual(r["anchors"], [108])
        self.assertEqual([s["source"] for s in r["stems"]], ["impact", "friction"])
        self.assertEqual(r["stems"][1]["length"], 30000)
        held = pcm[216000:246000].reshape(15, -1)
        peaks = np.max(abs(held), axis=1)
        self.assertGreater(peaks.min(), .01)
        self.assertGreater(peaks[0], 3 * peaks[1:].max())
        self.assertFalse(pcm[246000:].any())
        long, _ = render([dict(rows[0], duration_frames=15)], 132, 24)
        np.testing.assert_array_equal(pcm, long)

    def test_overlap_release_restrike_and_other_objects(self):
        rows = [event(kind="block", duration_frames=9), event(kind="block", frame=7),
                event(kind="miss", frame=9), event(kind="block", frame=10),
                event(kind="block", frame=12), event(kind="block", id="other", frame=12)]
        _, r = render(rows + [rows[-1].copy()], 24, 24)
        self.assertEqual(r["anchors"], [6, 10, 12])
        self.assertEqual([e["status"] for e in r["events"]],
                         ["start", "continued", "miss", "start", "start", "start", "duplicate"])
        self.assertEqual([s["length"] for s in r["stems"] if s["source"] == "friction"],
                         [6000, 2000, 2000, 2000])
        self.assertEqual(sum(s["source"] == "impact" for s in r["stems"]), 4)
        _, r = render([event(), event(frame=7)], 24, 24)
        self.assertEqual(r["anchors"], [6, 7])

    def test_continuous_moving_slide_and_speed_change(self):
        rows = [event(kind="slide", frame=f, contact_id="box", id=str(f),
                      duration_frames=6, speed=v, pan=p)
                for f, v, p in [(0, .3, -1.), (6, .3, -1.), (12, 6., 1.)]]
        pcm, r = render(rows, 24, 24)
        self.assertEqual(r["anchors"], [])
        self.assertFalse(pcm[:12000, 1].any())
        self.assertFalse(pcm[24000:, 0].any())
        self.assertFalse(pcm[35999:].any())
        self.assertGreater(np.std(pcm[24000:36000, 1]), 3 * np.std(pcm[:12000, 0]))
        self.assertTrue(np.all(np.std(pcm[11800:12200, 0].reshape(4, 100), axis=1) > .001))
        static, _ = render([dict(e, pan=0.) for e in rows], 24, 24)
        np.testing.assert_allclose(np.sum(static**2, axis=1), np.sum(pcm**2, axis=1), atol=1e-16)

    def test_shortening_picture_preserves_preceding_texture_until_fade(self):
        rows = [event(kind="slide", duration_frames=24)]
        short, _ = render(rows, 12, 24)
        long, _ = render(rows, 36, 24)
        np.testing.assert_array_equal(short[:-240], long[:len(short)-240])
        self.assertFalse(short[-1].any())

    def test_material_decay_brightness_and_force(self):
        cloth, wood, metal = [measure(material=m) for m in ("cloth", "wood", "metal")]
        for softer, harder in [(cloth, wood), (wood, metal)]:
            self.assertGreater(harder["centroid_hz"], 1.5 * softer["centroid_hz"])
            self.assertGreater(harder["late_pct"], 10 * softer["late_pct"])
        light, strong = measure(speed=1), measure(speed=9)
        self.assertGreater(strong["rms"], 3 * light["rms"])
        self.assertGreater(strong["centroid_hz"], light["centroid_hz"])
        self.assertLess(measure(kind="land")["centroid_hz"], wood["centroid_hz"] / 2)

    def test_absolute_fractional_clock_onset_and_picture_cut(self):
        fps = Fraction(30000, 1001)
        for kind in ("block", "hit", "land"):
            for material in ("metal", "wood", "cloth"):
                e = event(frame=np.int64(115), kind=kind, material=material, pan=np.float32(-1))
                pcm, r = render([e], 116, fps, 44100)
                start = round(115 * 44100 * 1001 / 30000)
                self.assertEqual(pcm.shape, (round(116 * 44100 * 1001 / 30000), 2))
                self.assertFalse(pcm[:, 1].any())
                self.assertEqual(np.flatnonzero(pcm[:, 0])[0], start)
                self.assertEqual(r["stems"][0]["sample"], start)
                self.assertLess(np.argmax(abs(pcm[:, 0])) - start, .010 * 44100)
                self.assertGreater(r["stems"][0]["decay_cut_samples"], 0)
                self.assertFalse(pcm[-1].any())
                json.dumps(r, allow_nan=False)

    def test_replace_attack_with_pulse_and_keep_rub(self):
        rows = [event(kind="block", duration_frames=9, pan=1.)]
        cues, bank = dry_stems(rows, 24, 24)
        pcm, r = render(rows, 24, 24)
        dry = np.zeros_like(pcm)
        pre, _ = mix(dry, cues, bank, fps=24, sr=48000)
        np.testing.assert_array_equal(pre * r["gain"], pcm)
        bank[cues[0]["kind"]] = np.array([.25])
        changed, _ = mix(dry, cues, bank, fps=24, sr=48000)
        self.assertEqual(changed[12000].tolist(), [0., .25])
        np.testing.assert_array_equal(changed[12001:30000, 1], bank[cues[1]["kind"]][1:])

    def test_linked_headroom_under_overlap(self):
        rows = [event(id=str(i), material="metal", speed=12, pan=.6) for i in range(24)]
        pcm, r = render(rows, 24, 24)
        self.assertGreater(r["peak_before"], 10.)
        self.assertAlmostEqual(r["peak_before"] * r["gain"], .8)
        self.assertAlmostEqual(np.max(abs(pcm)), .8)
        np.testing.assert_allclose(pcm[:, 1], 2 * pcm[:, 0])
        np.testing.assert_array_equal(render(rows[::-1], 24, 24)[0], pcm)

    def test_a_quiet_anchor_can_be_masked_by_an_earlier_tail(self):
        rows = [event(speed=12, material="metal"), event(frame=7, id="soft", material="cloth", speed=.25)]
        pcm, r = render(rows, 24, 24)
        self.assertEqual(r["anchors"], [6, 7])
        self.assertLess(abs(r["stems"][1]["peak_sample"] - 14000), 48)
        # 5 ms bins centered within 20 ms of the second anchor.
        rms = np.sqrt(np.mean(pcm.reshape(-1, 240, 2)**2, axis=(1, 2)))
        centers = (np.arange(len(rms)) + .5) * 240
        nearby = np.flatnonzero(abs(centers - 14000) <= 960)
        strongest = nearby[np.argmax(rms[nearby])]
        self.assertLess(centers[strongest], 14000 - 480)

    def test_invalid_inputs(self):
        for changes in (dict(speed=True), dict(speed=0), dict(speed=np.nan), dict(normal_speed=7),
                        dict(frame=24), dict(frame=.5), dict(duration_frames=-1), dict(pan=1.1),
                        dict(id=" "), dict(kind="swing"), dict(material="stone"), dict(pan=np.inf)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                render([event(**changes)], 24, 24)
        for frames, fps, rate in ((0, 24, 48000), (1, 0, 48000), (1, np.inf, 4), (2, 24, -1)):
            with self.assertRaises(ValueError):
                render([], frames, fps, rate)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            render([event(), event(pan=-1)], 24, 24)


if __name__ == "__main__":
    unittest.main()
