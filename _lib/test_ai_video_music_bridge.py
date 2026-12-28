"""Offline tests. Real Windows decoder/shotlist verification lives in verify_windows.py."""
import copy
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

if __package__:
    from . import ai_video_music_bridge as b
else:
    import ai_video_music_bridge as b

ROOT = Path(__file__).resolve().parents[1]
BANK = b.catalog(2)
if not BANK.is_file():
    raise unittest.SkipTest("Optional local track catalog is unavailable")
TRACKS = json.loads(BANK.read_bytes())["tracks"]
ROW = next(t for t in TRACKS if t["id"] == "USUAN1600039")


def fake_query(row, **kwargs):
    raw = json.dumps({"schema": "music_bank_measured_v3", "tracks": [row]}).encode()
    with patch.object(Path, "read_bytes", return_value=raw):
        return b.query("mock", 18, 9, **kwargs)[0]


class BridgeTests(unittest.TestCase):
    def test_wave2_known_window(self):
        p = b.query(BANK, 18, 9, archetype="vibe_coding", commercial_only=True)[0]
        self.assertEqual((p["title"], p["trim_start_s"], p["drop_s"], p["trim_end_s"]),
                         ("District Four", 165.26, 174.26, 183.26))
        self.assertEqual(p["timeline_drop_s"], 9)
        self.assertEqual(p["anchor_error_ms"], 0)
        self.assertIn("atrim=start_sample=7932480:end_sample=8796480", p["trim_filter"])
        self.assertIn(ROW["attribution_text"], p["attribution_block"])
        self.assertIn(ROW["license_url"], p["attribution_block"])
        self.assertIn("Changes:", p["attribution_block"])
        self.assertEqual(p["audio_analysis"]["drop_candidates"], [{"t": 9}])
        self.assertEqual(p["audio_analysis"]["onsets_s"], [6.58, 9.0, 10.56])

    def test_fractional_twist_and_boundaries(self):
        for dur, twist in [(12, 5.500007), (17.125, 8.12345678), (15, 7.3), (10, 4.5)]:
            for p in b.query(BANK, dur, twist):
                self.assertLessEqual(p["anchor_error_ms"], .5 * 1000 / b.SR + 1e-8)
                self.assertLess(abs(p["drop_s"] - p["trim_start_s"] - twist) * 1000, 30)
                self.assertEqual(p["trim_end_sample"] - p["trim_start_sample"], round(dur * b.SR))
                self.assertGreaterEqual(p["trim_start_s"], 0)
                self.assertGreaterEqual(p["drop_event"]["macro_drop_db"], 3.0)
                self.assertGreaterEqual(p["drop_event"]["macro_mobile_drop_db"], 2.5)
        for d, t in [(0, 1), (12, 12), (8, 0), (10, -1), (1500, 90), (10, float("nan")), (float("inf"), 1)]:
            with self.assertRaises(b.BridgeError):
                b.query(BANK, d, t)

    def test_conditional_requires_explicit_opt_in_and_is_reference_only(self):
        commercial = {t["id"] for t in b.query(BANK, 18, 9, commercial_only=True)}
        all_matches = b.query(BANK, 18, 9, commercial_only=False)
        self.assertEqual({t["id"] for t in all_matches} - commercial, {"royalty", "mortals"})
        for plan in all_matches:
            if plan["id"] not in commercial:
                self.assertEqual(plan["rights"], "ncs_conditional")
                self.assertNotIn("trim_filter", plan)
                with self.assertRaises(b.BridgeError):
                    b.master_plan(plan)
        for row in TRACKS:
            if row.get("tier") == "B" or row.get("commercial_template_safe") is False:
                with self.assertRaises(b.BridgeError):
                    fake_query(row, commercial_only=True)
                if row["tier"] == "B":
                    with self.assertRaises(b.BridgeError):
                        fake_query(row, commercial_only=False)
        with self.assertRaises(b.BridgeError):
            b.query(BANK, 18, 9, commercial_only=None)

    def test_inconsistent_license_and_measurement_are_excluded(self):
        for bad in (dict(license_name="CC BY-ND 4.0"), dict(license="CC BY-NC 4.0"),
                    dict(license_url="https://example.org/"), dict(credit=""), dict(license_verified=False),
                    dict(attribution_text=""), dict(commercial_template_safe=1), dict(license_tier="B"),
                    dict(workflow="clean_plus_native"), dict(native_mount_only=True), dict(native_mount_required=True),
                    dict(license_policy="NCS conditional"), dict(needs_measurement=True),
                    dict(source="https://ncs.io/royalty"), dict(file_sha256="0" * 64),
                    dict(measurement=None), dict(measurement={**ROW["measurement"], "sample_rate": 44100}),
                    dict(measurement={**ROW["measurement"], "full_decode": {"exit_code": 1, "error_bytes": 8}})):
            with self.subTest(fields=list(bad)), self.assertRaises(b.BridgeError):
                fake_query({**ROW, **bad}, commercial_only=False)

    def test_cc0_and_new_buckets(self):
        # Exercise parser fields only. Fixture does not amend any real track's terms.
        row = dict(ROW, title="Fixture", artist=["Test"], id="fixture", source="https://example.org/fixture",
                   license="CC0 1.0", license_name="CC0 1.0", license_url=b.LICENSES["CC0 1.0"],
                   credit="Fixture", attribution_text="Fixture", bucket="electronic_phonk_bass")
        self.assertEqual(fake_query(row, mood="aggressive", bucket=row["bucket"])["id"], "fixture")
        for key in ("mood", "archetype", "bucket", "track_id"):
            with self.assertRaises(b.BridgeError):
                fake_query(row, **{key: "unlisted"})

    def test_intros_rests_weak_partial_and_unverified_macro_candidates_rejected(self):
        row = copy.deepcopy(ROW)
        m = row["measurement"]
        good = dict(m["drop_candidates"][0], macro_drop_db=3.0, macro_mobile_drop_db=2.5)
        m["drop_candidates"] = [good]
        self.assertEqual(fake_query(row)["drop_event"], good)
        for delta in [dict(is_intro_ramp=True), dict(verified_onset=False), dict(is_rhythmic_rest_only=True),
                      dict(macro_mobile_drop_db=2.49), dict(macro_drop_db=2.99), dict(macro_drop_db=None),
                      dict(t=1.22), dict(t=5.01), dict(t=m["duration_s"]-6), dict(combined_score=None),
                      dict(macro_drop_db=.05, macro_mobile_drop_db=.1, pre_dip_db=25, mobile_punch_db=24)]:
            m["drop_candidates"] = [dict(good, **delta)]
            with self.assertRaises(b.BridgeError):
                fake_query(row)

    def test_malformed_bank(self):
        with self.assertRaisesRegex(b.BridgeError, "cannot open bank"):
            b.query(ROOT / "absent.json", 12, 5)
        for raw in (b"{", b"[]", b"{}", b'{"schema":"music_bank_measured_v2","tracks":null}'):
            with patch.object(Path, "read_bytes", return_value=raw), self.assertRaises(b.BridgeError):
                b.query("broken", 18, 9)

    def test_missing_and_changed_files_do_not_reach_ffmpeg(self):
        p = fake_query(ROW)
        with patch.object(b.subprocess, "run") as runner:
            with self.assertRaisesRegex(b.BridgeError, "offline or missing"):
                b.master_plan(dict(p, audio_path=str(ROOT / "missing.mp3")))
            with patch.object(Path, "is_file", return_value=True), patch.object(Path, "open", return_value=io.BytesIO(b"other")):
                with self.assertRaisesRegex(b.BridgeError, "SHA-256"):
                    b.master_plan(p)
            runner.assert_not_called()

    def test_snap_protects_requested_reveal(self):
        p = fake_query(ROW)
        def anatomy_report(frame):
            def snap_shotlist(s, analysis, **kw):
                self.assertEqual(analysis["drop_candidates"], [{"t": 9.0}])
                self.assertEqual(s["shots"][1]["duration_s"], 9)
                return dict(audio_plan=dict(boundaries_frames=[0, frame, 540],
                    cuts=[dict(provisional_s=9, snapped_s=9, snapped=True)]))
            return SimpleNamespace(snap_shotlist=snap_shotlist)
        self.assertEqual(b.snap(p, anatomy=anatomy_report(270))["reveal_frame"], 270)
        with self.assertRaisesRegex(b.BridgeError, "30 ms"):
            b.snap(p, anatomy=anatomy_report(271))
        with self.assertRaisesRegex(b.BridgeError, "frame grid"):
            b.snap(p, anatomy=anatomy_report(270), fps=24)

    def test_ebu_remeasurement_and_rejection(self):
        gain, out, peak = b._calibrate(lambda _: (-14.01, -3), (-17, -6))
        self.assertIn("volume=3.00dB", gain)
        measures = iter([(-13.60, -2.3), (-14.0, -2.7)])
        limiter, out, peak = b._calibrate(lambda _: next(measures), (-12.5, -.1))
        self.assertIn("alimiter=", limiter)
        self.assertIn("latency=1", limiter)
        self.assertEqual((out, peak), (-14.0, -2.7))
        with self.assertRaisesRegex(b.BridgeError, "cannot certify"):
            b._calibrate(lambda _: (-14.0, -1.8), (-12.5, -.1))

    def test_cli_offline_and_errors(self):
        args = ["--bank", str(BANK), "--duration-s", "18", "--twist-s", "9", "--archetype", "vibe_coding"]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(b.main(args + ["--commercial-only", "--metadata-only"]), 0)
            p = json.loads(out.getvalue())
            self.assertFalse(p["local_master_verified"])
            self.assertNotIn("ffmpeg_argv", p)
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(b.main(args + ["--include-conditional"]), 2)
            self.assertIn("error", json.loads(err.getvalue()))

    def test_real_v3_when_packaged(self):
        bank = b.catalog()
        self.assertTrue(bank.is_file(), bank)
        with patch.dict(b.os.environ, AI_VIDEO_MUSIC_BANK=str(BANK)), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(b.main(["--duration-s", "18", "--twist-s", "9", "--metadata-only"]), 0)
            self.assertEqual(json.loads(out.getvalue())["bank_sha256"], b.sha256(BANK.read_bytes()).hexdigest())
        plan = b.query(bank, 12, 5.5, track_id="oga-197532")[0]
        self.assertEqual(plan["bucket"], "epic_cinematic_climax")
        self.assertIn("wave3_tracks", plan["audio_path"])
        match = b.query(bank, 18, 9, track_id=ROW["id"])[0]
        self.assertEqual(match["drop_s"], 174.26)
        for row in b.query(bank, 15, 7):
            self.assertIs(row["commercial_template_safe"], True)
            self.assertLessEqual(row["anchor_error_ms"], 30)
        for track in json.loads(bank.read_bytes())["tracks"]:
            if not track.get("bucket") or track.get("commercial_template_safe") is not True:
                continue
            m = track["measurement"]
            if any(5.5 <= e["t"] <= m["duration_s"]-6.5 and not e["is_rhythmic_rest_only"]
                   and (e["macro_drop_db"] or 0) >= 3 and (e["macro_mobile_drop_db"] or 0) >= 2.5
                   for e in m["drop_candidates"]):
                p = b.query(bank, 12, 5.5, bucket=track["bucket"], track_id=track["id"])[0]
                self.assertEqual(p["id"], track["id"])


if __name__ == "__main__":
    unittest.main()
