"""Cross-check the audio, shotlist and playback guards without rendering."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audio_anatomy as audio
import shotlist_gate as gate
import timeline_guard as timeline


class TimingTests(unittest.TestCase):
    def test_snap_reaches_both_guards(self):
        groove = HERE / "showcase/out/directions/groove.wav"
        if not groove.is_file():
            self.skipTest("groove.wav unavailable")
        analysis, _, _ = audio.analyze_audio(groove)
        snap = audio.snap_cuts_to_drops(analysis, [2.5, 2.5])
        self.assertEqual(snap["shot_durations_s"], [3.02, 1.98])
        shots = [dict(duration_s=d, scene_id="a", shot_size="CU", subject_action="抽象粒子花纹")
                 for d in snap["shot_durations_s"]]
        plan = dict(project_id="sample", aspect_ratio="16:9", shots=shots)
        self.assertEqual(gate.validate_shotlist(plan)["errors"], [])
        self.assertTrue(timeline.assert_shot_segments(shots)["ok"])
        self.assertFalse(gate.validate_shotlist(plan, min_shot_s=2)["ok"])
        shots[0]["src_clip_duration_s"] = 2.5
        self.assertFalse(gate.validate_shotlist(plan)["ok"])

    def test_snap_rejects_impossible_or_invalid_inputs(self):
        for duration, shots, kwargs in (
            (0.7, [1, 1, 1], {}), (2.9, [1, 1, 1], {}), (0, [1], {}),
            (3, [0.2, 0.2], dict(min_shot_s=0.4)),
            (3, [0.1, 1.9], dict(min_shot_s=0.4, tolerance_s=0.05)),
            (3, [float("nan"), 1], {}), (float("inf"), [1], {}),
            (3, [1], dict(tolerance_s=-0.1)), (3, [1], dict(min_shot_s=0)),
        ):
            with self.subTest(duration=duration, shots=shots, kwargs=kwargs), self.assertRaises(ValueError):
                audio.snap_cuts_to_drops({"duration_s": duration}, shots, **kwargs)

    def test_snap_reserves_room_for_later_cuts(self):
        analysis = {"duration_s": 3, "drop_candidates": [{"t": 1.6}]}
        result = audio.snap_cuts_to_drops(analysis, [1, 0.2, 1.8], min_shot_s=0.4)
        # 1.6s is too late for the first cut, but fits the second perfectly.
        self.assertEqual(result["boundaries_s"], [0, 1, 1.6, 3])
        self.assertFalse(result["cuts"][0]["snapped"])
        self.assertTrue(result["cuts"][1]["snapped"])
        no_drop = audio.snap_cuts_to_drops({"duration_s": 3}, [1, 0.2, 1.8], min_shot_s=0.4)
        self.assertEqual(no_drop["boundaries_s"], [0, 1, 1.4, 3])
        short = audio.snap_cuts_to_drops({"duration_s": 3}, [1, 0.2, 1.8])
        self.assertEqual(short["shot_durations_s"], [1, 0.2, 1.8])
        self.assertEqual(audio.snap_cuts_to_drops({"duration_s": 1.2}, [0.4] * 3)["shot_durations_s"], [0.4] * 3)

    def test_plan_cli_and_both_strict_guards(self):
        folder = HERE / "showcase/out/directions"
        source = folder / "sample_plan.json"
        groove = folder / "groove.wav"
        if not (source.is_file() and groove.is_file()):
            self.skipTest("audition assets unavailable")
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "render_plan.json"
            cmd = [sys.executable, str(HERE / "audio_anatomy.py"), "snap", str(groove),
                   "--plan", str(source), "--out", str(dest)]
            subprocess.run(cmd, check=True, capture_output=True)
            result = json.loads(dest.read_text())
            self.assertEqual(result["audio_plan"]["boundaries_frames"], [0, 91, 150])
            self.assertEqual([s["duration_frames"] for s in result["shots"]], [91, 59])
            self.assertEqual(result["audio_plan"]["cuts"][0]["snapped_s"], 3.02)
            for entry in (["shotlist_gate.py", "--validate"], ["timeline_guard.py"]):
                args = [sys.executable, str(HERE / entry[0]), *entry[1:], str(dest), "--strict"]
                report = json.loads(subprocess.check_output(args))
                self.assertTrue(report["ok"])
                self.assertEqual(report["total_duration_s"], 5)

    def test_plan_snap_does_not_corrupt_source_or_invent_cuts(self):
        plan = dict(project_id="x", aspect_ratio="9:16", fps=30, shots=[dict(duration_s=.1), dict(duration_s=6.9)])
        analysis = dict(duration_s=7, drop_candidates=[dict(t=.2)])
        result = audio.snap_shotlist(plan, analysis)
        self.assertEqual(result["audio_plan"]["boundaries_frames"], [0, 6, 210])
        self.assertEqual(plan["shots"][0], {"duration_s": .1})
        # The closest peak at 2 ms rounds to frame zero. Try another real peak.
        crowded = dict(duration_s=7, drop_candidates=[dict(t=.002), dict(t=.3)])
        self.assertEqual(audio.snap_shotlist(plan, crowded)["audio_plan"]["boundaries_frames"], [0, 9, 210])
        for bad in ({**analysis, "duration_s": 6.9}, {"duration_s": 7},
                    dict(duration_s=7, drop_candidates=[dict(t=.002)])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audio.snap_shotlist(plan, bad)
        for extra in (dict(src_t0=0, src_t1=.1), dict(src_clip_duration_s=.1), dict(duration_frames=10)):
            shots = [{**plan["shots"][0], **extra}, plan["shots"][1]]
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                audio.snap_shotlist({**plan, "shots": shots}, analysis)

    def test_plan_rejects_frame_or_cut_drift(self):
        raw = dict(project_id="x", aspect_ratio="9:16", fps=30, shots=[dict(duration_s=.5), dict(duration_s=6.5)])
        for s in raw["shots"]:
            s["src_clip_duration_s"] = s["duration_s"]
        self.assertTrue(gate.validate_shotlist(raw)["ok"])
        for s in raw["shots"]:
            del s["src_clip_duration_s"]
        analysis = dict(duration_s=7, drop_candidates=[dict(t=.5)])
        for case in ("duration", "boundary", "cut", "gap"):
            plan = audio.snap_shotlist(raw, analysis)
            if case == "duration":
                plan["shots"][0]["duration_frames"] += 1
            if case == "boundary":
                plan["audio_plan"]["boundaries_frames"][1] -= 1
            if case == "cut":
                plan["audio_plan"]["cuts"][0]["snapped_s"] += .05
            if case == "gap":
                plan["shots"][1].update(t0=.51, t1=7.01)
            with self.subTest(case=case):
                self.assertFalse(gate.validate_shotlist(plan)["timeline_guard"]["ok"])

    def test_dense_cuts_need_measured_attacks(self):
        raw = dict(project_id="x", aspect_ratio="9:16", fps=30, shots=[dict(duration_s=.2)] * 3)
        pcm = np.zeros((600, 2))
        pcm[100:120] = .0001  # near-silent artifact
        pcm[200:260] = pcm[400:460] = .5
        with patch.object(audio, "load_audio", return_value=(pcm, 1000)), patch.object(audio, "measure_loudness", return_value={"lufs": None, "true_peak_dbfs": None}):
            rep, _, _ = audio.analyze_audio("test")
        self.assertEqual(rep["onsets_s"], [.2, .4])
        self.assertEqual(rep["drop_candidates"], [])
        synced = audio.snap_shotlist(raw, rep)["audio_plan"]
        self.assertEqual(synced["boundaries_frames"], [0, 6, 12, 18])
        self.assertTrue(all(c["event"] == "onset" for c in synced["cuts"]))

    def test_strict_limits_and_frame_gaps(self):
        trace = [dict(src_clip_id="a", out_t=i/30, src_t=i/30) for i in range(4)]
        for opts in (dict(min_rate=float("nan")), dict(max_rewind_or_loop_s=float("inf")),
                     dict(min_rate=.5), dict(max_rewind_or_loop_s=1)):
            with self.subTest(opts=opts):
                self.assertFalse(timeline.assert_shot_segments([dict(duration_s=1)], raise_on_fail=False, **opts)["ok"])
                self.assertFalse(timeline.assert_frame_trace(trace, raise_on_fail=False, **opts)["ok"])
        self.assertFalse(timeline.assert_frame_trace(trace[::2], raise_on_fail=False)["ok"])
        for flag in ("is_still", "intentional_freeze"):
            self.assertFalse(timeline.assert_frame_trace([{**r, flag: True} for r in trace], raise_on_fail=False)["ok"])

    def test_guard_reads_shotlist_aliases_and_rejects_conflicts(self):
        path = HERE.parent / "reference/MultiShot_VideoAgent/shotlist_example.json"
        plan = json.loads(path.read_text())
        self.assertEqual(timeline.assert_shot_segments(plan["shots"])["segments"],
                         gate.validate_shotlist(plan)["timeline_guard"]["segments"])
        for shot in (dict(t0=0, t1=1, duration_s=2), dict(duration_s=float("nan")),
                     dict(duration_s=.1, is_still_image=True, src_t0=1, src_t1=0),
                     dict(duration_s=.1, intentional_impact_freeze=True, src_t0=1, src_t1=0),
                     dict(duration_s=1, src_t0=0), dict(duration_s=1, src_t0=0, src_t1=2, src_clip_duration_s=1),
                     dict(duration_s=1, src_clip_duration_s=0.9195)):
            with self.subTest(shot=shot):
                self.assertFalse(timeline.assert_shot_segments([shot], raise_on_fail=False)["ok"])
                self.assertFalse(gate.validate_shotlist({**plan, "shots": [shot]})["ok"])

    def test_trace_short_runs_and_invalid_times(self):
        def trace(rate):
            return [dict(src_clip_id="a", out_t=i/30, src_t=i/30*rate) for i in range(7)]

        self.assertTrue(timeline.assert_frame_trace(trace(0.92))["ok"])
        valid = trace(1)
        for frames in ([], valid[:1], trace(0.5), trace(0.9195), valid[:2] + valid, trace(float("nan")),
                       [valid[2], {**valid[1], "out_t": 0.1}, {**valid[0], "out_t": 0.2}]):
            with self.subTest(frames=frames), self.assertRaises(timeline.TimelineGuardError):
                timeline.assert_frame_trace(frames)
        with self.assertRaises(timeline.TimelineGuardError):
            timeline.assert_shot_segments([])

    def test_frame_trace_loop_at_limit_and_above(self):
        for repeated, allowed in ((12, True), (13, False)):
            frames = [dict(out_t=i/30, src_clip_id="a", src_t=(i%30)/30) for i in range(30 + repeated)]
            self.assertEqual(timeline.assert_frame_trace(frames, raise_on_fail=False)["ok"], allowed)
            # Count the final frame even when a cutaway separates the two runs.
            frames[30:30] = [dict(out_t=0, src_clip_id="b", src_t=i/30) for i in range(2)]
            for i, frame in enumerate(frames):
                frame["out_t"] = i / 30
            self.assertEqual(timeline.assert_frame_trace(frames, raise_on_fail=False)["ok"], allowed)

    def test_init_requires_explicit_choice_of_example(self):
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "plan.json"
            cmd = [sys.executable, str(HERE / "shotlist_gate.py"), "--init", str(dest)]
            subprocess.run(cmd, check=True, capture_output=True)
            self.assertEqual(json.loads(dest.read_text())["shots"], [])
            subprocess.run(cmd + ["--example"], check=True, capture_output=True)
            self.assertTrue(gate.validate_shotlist(json.loads(dest.read_text()))["ok"])


if __name__ == "__main__":
    unittest.main()
