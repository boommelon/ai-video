"""Regression tests for the audio checks on delivered media. No rendering or ASR."""
import json
from pathlib import Path
import subprocess
import unittest
import tempfile
from unittest.mock import patch

import audit_v3 as audit


def result(lufs="-14.00", tp="-1.00", rc=0):
    # FFmpeg logs both the actual input and the hypothetical normalized output.
    data = dict(input_i=lufs, input_tp=tp, output_i="-14.00", output_tp="-1.00")
    return subprocess.CompletedProcess([], rc, stderr="[Parsed_loudnorm_0 @ 0x1]\n" + json.dumps(data))


class AudioAuditTests(unittest.TestCase):
    def inspect(self, response, audio=1, features=None, **options):
        av = dict(width=720, height=1280, vertical=1, dur_file=5, v_bright_std_t=0.3,
                  v_motion=0.04, v_motion_3s=0.05, v_bright=0.7, v_ui_right_edge=0.01,
                  v_ui_bot_edge=0.02, a_has=audio, a_db_p95=-7.16)
        if options.get("profile") == "a_line_16x9":
            av.update(width=1280, height=720, vertical=0, dur_file=12, v_sub_contrast=0.45,
                      a_voice_snr_proxy=10, a_silence=0.15, first_cut_t=6, v_static_ratio=0.1,
                      v_max_static_run=2, v_scene_diversity=0.5, stage_fully_still_ratio=0.01,
                      micro_flicker_per_min=0, macro_stage_shift_per_min=3)
        av.update(features or {})
        with (patch.object(audit, "AV2") as av2,
              patch.object(audit, "compute_v3_signals", return_value={}),
              patch.object(audit, "compute_first_frame_signals", return_value={}),
              patch.object(audit.subprocess, "run", return_value=response) as run):
            av2.one.return_value = ("sample", av, None)
            report = audit.audit("preview.mp4", strict=True, skip_asr=True, **options)
        if audio:
            run.assert_called_once()
            args = run.call_args.args[0]
            self.assertIn("-vn", args)
            self.assertEqual(args[args.index("-map") + 1], "0:a:0")
        json.dumps(report, allow_nan=False)
        return report, {item["metric"] for item in report["failed_checks"]}

    def test_excess_peak_alone_fails_despite_safe_rms_and_normalized_output(self):
        report, failed = self.inspect(result("-13.89", "+0.06"))
        self.assertEqual(failed, {"true_peak_dbtp"})
        self.assertEqual(report["summary"]["lufs"], -13.89)
        self.assertEqual(report["summary"]["true_peak_dbtp"], 0.06)
        self.assertEqual(report["features"]["a_db_p95"], -7.16)

    def test_inclusive_limits_without_rounding(self):
        for lu, tp, failed in [
            (-15.5, -1, set()), (-12.5, -1, set()), (-14, -0.99, {"true_peak_dbtp"}),
            (-15.51, -1.01, {"lufs"}), (-12.49, -1.01, {"lufs"}),
        ]:
            with self.subTest(lufs=lu, peak=tp):
                self.assertEqual(self.inspect(result(lu, tp))[1], failed)

    def test_no_audio_cannot_pass(self):
        report, failed = self.inspect(result(), audio=0, profile="b_line_9x16", vibe_paradigm="one_shot_sim")
        self.assertEqual(failed, {"stream_valid", "lufs", "true_peak_dbtp"})
        self.assertIsNone(report["summary"]["true_peak_dbtp"])

    def test_decode_error_incomplete_stats_and_silence_cannot_pass(self):
        for response in (result(rc=1), result("-inf", "-inf"), result("nan", None),
                         subprocess.CompletedProcess([], 0, stderr='{"output_tp":"-1.00"}')):
            with self.subTest(response=response):
                self.assertEqual(self.inspect(response)[1], {"lufs", "true_peak_dbtp"})

    def test_legacy_lufs_entry_point(self):
        with patch.object(audit.subprocess, "run", return_value=result("-14.23")):
            self.assertEqual(audit.measure_lufs("input.mp4"), -14.23)

    def test_no_implicit_pacing_or_layout(self):
        still = dict(negative_space_ratio=.2, dur_file=25, first_cut_t=24, cuts_per_min=0, v_static_ratio=.9)
        for profile in ("b_line_9x16", "tier1_only", "auto"):
            report, failed = self.inspect(result(), features=still, profile=profile)
            self.assertFalse(failed)
            self.assertFalse(report["advisory_warnings"])
        legacy, _ = self.inspect(result(), features=still, profile="b_line_9x16", vibe_paradigm="beat_cut_vibe")
        self.assertIn("negative_space_ratio", {w["metric"] for w in legacy["advisory_warnings"]})
        self.assertFalse(self.inspect(result(), features={"dur_file": 1.5})[1])

    def test_a_line_cut_timing_is_advisory_until_explicitly_requested(self):
        report, failed = self.inspect(result(), profile="a_line_16x9")
        self.assertEqual(failed, set())
        self.assertIn("first_cut_t", {w["metric"] for w in report["advisory_warnings"]})
        _, failed = self.inspect(result(), profile="a_line_16x9", strict_ppt=True)
        self.assertEqual(failed, {"first_cut_t"})

    def test_profile_cannot_waive_audio_limits(self):
        profile = dict(id="test", safety_redlines=dict(lufs_range=[-18, -10], a_db_p95_max=-0.5))
        with patch("profiles.loader.load_profile", return_value=profile):
            report, failed = self.inspect(result("-17.5", "-0.72"), profile="test")
        self.assertEqual(failed, {"lufs", "true_peak_dbtp"})
        self.assertIn("a_db_p95", {c["metric"] for c in report["safety_checks"]})

    def test_missing_meter_or_unreadable_stream(self):
        with patch.object(audit.subprocess, "run", side_effect=OSError):
            self.assertEqual(audit.measure_loudness("input.mp4"), (None, None))

    def test_actual_preview_if_available(self):
        preview = Path(__file__).resolve().parents[1] / "b-vibe/b004-dimension-breakout/out/b004_v4_clear_preview.mp4"
        if not preview.is_file():
            self.skipTest("local regression preview unavailable")
        lu, tp = audit.measure_loudness(str(preview))
        self.assertAlmostEqual(lu, -13.89, delta=0.1)
        self.assertAlmostEqual(tp, 0.06, delta=0.1)


class DeliveryTests(unittest.TestCase):
    @staticmethod
    def box(kind, data=b""):
        return (8 + len(data)).to_bytes(4, "big") + kind + data

    def test_faststart_uses_box_order_not_text_in_payload(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.mp4"
            media = self.box(b"mdat", b"moov")
            movie = self.box(b"moov", b"mvhd")
            for payload, valid in ((movie + media, True), (media + movie, False), (movie, False),
                                   (b"\0\0\0\1free" + (16).to_bytes(8, "big") + movie + media, True),
                                   (movie + media[:-1], False), (b"\0\0\0\0free" + movie + media, False)):
                with self.subTest(valid=valid):
                    p.write_bytes(payload)
                    self.assertIs(audit.is_faststart(p), valid)

    def test_preview_failures_invalidate_pair(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "preview.mp4"
            p.write_bytes(self.box(b"moov", b"mvhd") + self.box(b"mdat", b"bytes"))
            master = dict(features=dict(width=1920, height=1080, dur_file=5))
            preview = dict(features=dict(width=1280, height=720, dur_file=5), safety_checks=[
                dict(metric="true_peak_dbtp", value=-1.1, rule="<= -1.0 dBTP", ok=True, tier="safety_redline")])
            def failures():
                return {x["metric"] for x in audit.delivery_checks(master, preview, p) if not x["ok"]}
            self.assertFalse(failures())
            preview["safety_checks"][0].update(ok=False, value=0.06)
            self.assertEqual(failures(), {"preview.true_peak_dbtp"})
            preview["features"].update(width=720, height=1280, dur_file=4.5)
            master["features"].update(width=1280, height=720)
            p.write_bytes(self.box(b"mdat", b"x" * 3_000_000) + self.box(b"moov"))
            self.assertEqual(failures(), {"preview.true_peak_dbtp", "preview.bytes", "preview.faststart",
                                          "preview.aspect", "preview.duration", "master.resolution"})

    def test_corrupt_preview_does_not_reuse_old_audit(self):
        import studio
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "out").mkdir()
            studio.write_json(root / "episode.json", dict(id="sample", preview_mp4="out/test.mp4"))
            (root / "out/sample.mp4").write_bytes(b"master")
            (root / "out/test.mp4").write_bytes(b"broken")
            studio.write_json(root / "out/audit_v3.json", dict(summary=dict(safety_passed=1, safety_total=1)))
            with patch.object(studio.subprocess, "run", return_value=subprocess.CompletedProcess([],1,"","error")) as run:
                with self.assertRaises(RuntimeError):
                    studio.cmd_audit(root, strict=True)
            self.assertIn("--preview", run.call_args.args[0])
            self.assertEqual(studio.load_state(root)["stages"]["audit"]["status"], "fail")

    def test_preview_added_changed_or_missing_requires_new_audit(self):
        import studio
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "out").mkdir()
            studio.write_json(root / "episode.json", dict(id="sample", design_mode="blank"))
            master, preview = root / "out/sample.mp4", root / "out/sample_preview.mp4"
            master.write_bytes(b"master")
            rec = dict(status="pass", mp4_sha=studio.sha256_file(master))
            studio.save_stage(root, "audit", rec)
            self.assertEqual(studio.cmd_status(root)["next"]["stage"], "preview")
            preview.write_bytes(b"first")
            self.assertEqual(studio.cmd_status(root)["next"]["stage"], "audit")
            rec.update(preview_sha=studio.sha256_file(preview), preview_mp4="out/sample_preview.mp4")
            studio.save_stage(root, "audit", rec)
            self.assertEqual(studio.cmd_status(root)["next"]["stage"], "review")
            preview.write_bytes(b"second")
            self.assertEqual(studio.cmd_status(root)["stages"]["audit"], "stale")
            preview.rename(root / "moved.mp4")
            self.assertEqual(studio.cmd_status(root)["next"]["stage"], "audit")


if __name__ == "__main__":
    unittest.main()
