"""V5.2 Upgrade End-to-End Regression & Hard-Assertion Tests (_lib/test_v52_upgrade.py)."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import ace_step_pro  # noqa: E402
import audio_anatomy  # noqa: E402
import shotlist_gate  # noqa: E402
import timeline_guard  # noqa: E402
import visual_ecg  # noqa: E402


def test_timeline_guard_passes_realtime_and_short_freeze():
    fps = 30.0
    g = timeline_guard.TimelineGuard(fps=fps)
    # 2.5s @ 1.0x real-time
    for i in range(75):
        g.record(i / fps, "clip_a", i / fps)
    # 0.25s intentional beat-drop impact freeze (allowed <= 0.40s)
    for i in range(75, 82):
        g.record(i / fps, "clip_a", 2.5, intentional_freeze=True)
    # 2.5s @ 1.25x fast energetic clip_b
    for k in range(75):
        g.record((82 + k) / fps, "clip_b", k / fps * 1.25)
    rep = g.assert_valid(raise_on_fail=True)
    assert rep["ok"] is True
    assert rep["frame_count"] == 157
    print("[PASS] test_timeline_guard_passes_realtime_and_short_freeze")


def test_timeline_guard_blocks_clico_v7_slowmo():
    # Reproduces Clico V7 bug: 6.0s clip stretched to 10.5s (~0.57x slow-mo)
    fps = 30.0
    g = timeline_guard.TimelineGuard(fps=fps)
    total = int(10.5 * fps)
    for i in range(total):
        t = i / fps
        g.record(t, "walkout_master", t * (6.0 / 10.5))
    try:
        g.assert_valid(raise_on_fail=True)
        raise AssertionError("Expected TimelineGuardError for 0.57x slow-mo!")
    except timeline_guard.TimelineGuardError as e:
        assert "SLOW-MO" in str(e), f"unexpected error text: {e}"
    print("[PASS] test_timeline_guard_blocks_clico_v7_slowmo")


def test_timeline_guard_blocks_clico_v8_loop_and_rewind():
    # Reproduces Clico V8 bug: 4.5s normal then ping-pong rewind loop of last 1.5s
    fps = 30.0
    g = timeline_guard.TimelineGuard(fps=fps)
    fi = 0
    # 4.5s forward
    for k in range(int(4.5 * fps)):
        g.record(fi / fps, "walkout_master", k / fps)
        fi += 1
    # 1.5s backward (rewind!)
    for k in range(int(1.5 * fps)):
        g.record(fi / fps, "walkout_master", 4.5 - k / fps)
        fi += 1
    # 1.5s forward again over same interval (loop!)
    for k in range(int(1.5 * fps)):
        g.record(fi / fps, "walkout_master", 3.0 + k / fps)
        fi += 1

    try:
        g.assert_valid(raise_on_fail=True)
        raise AssertionError("Expected TimelineGuardError for rewind/loop!")
    except timeline_guard.TimelineGuardError as e:
        msg = str(e)
        assert "REWIND" in msg or "LOOP" in msg, f"unexpected error text: {msg}"

    # Also test segment-level forward loop (repeating 1.2s clip twice without rewind)
    rep_seg = timeline_guard.assert_shot_segments(
        [
            {"shot_id": "S1", "out_t0": 0.0, "out_t1": 2.0, "src_clip_id": "c1", "src_t0": 0.0, "src_t1": 2.0},
            {"shot_id": "S2", "out_t0": 2.0, "out_t1": 3.2, "src_clip_id": "c1", "src_t0": 0.8, "src_t1": 2.0},
        ],
        raise_on_fail=False,
    )
    assert not rep_seg["ok"], "Expected segment-level loop > 0.40s to fail"
    assert any("LOOPING" in v for v in rep_seg["violations"])
    print("[PASS] test_timeline_guard_blocks_clico_v8_loop_and_rewind")


def test_shotlist_gate_pass_and_blocks():
    ex_path = ROOT / "reference/MultiShot_VideoAgent/shotlist_example.json"
    ex = json.loads(ex_path.read_text(encoding="utf-8"))
    ok_rep = shotlist_gate.validate_shotlist(ex)
    assert ok_rep["ok"], f"example shotlist failed: {ok_rep['errors']}"

    bad = {
        "project_id": "bad_abstract_slowmo",
        "aspect_ratio": "9:16",
        "shots": [
            {
                "shot_id": "S01_too_long_abstract",
                "t0": 0.0,
                "t1": 7.5,
                "scene_id": "void",
                "shot_size": "WS",
                "subject_action": "黑底转圈粒子配虚空鸡汤文字慢慢浮现",
                "video_model": "seedance_2_5",
                "src_clip_duration_s": 4.0,
            },
            {
                "shot_id": "S02_no_contrast",
                "t0": 7.5,
                "t1": 10.5,
                "scene_id": "void",
                "shot_size": "WS",
                "subject_action": "继续旋转",
                "video_model": "seedance_2_5",
            },
        ],
    }
    bad_rep = shotlist_gate.validate_shotlist(bad)
    assert not bad_rep["ok"]
    joined = "\n".join(bad_rep["errors"])
    assert "consistency_anchor" in joined
    assert "SLOW-MO" in joined
    assert "outside allowed" not in joined and "abstract screensaver" not in joined
    assert "consecutive shot repeats" in "\n".join(bad_rep["warnings"])
    limited = shotlist_gate.validate_shotlist(bad, min_shot_s=2, max_shot_s=4)
    assert any("outside allowed" in e for e in limited["errors"])
    print("[PASS] test_shotlist_gate_pass_and_blocks")


def test_multishot_template_dry_run():
    tpl = ROOT / "reference/MultiShot_VideoAgent/assemble_multishot_template.py"
    ex = ROOT / "reference/MultiShot_VideoAgent/shotlist_example.json"
    p = subprocess.run([sys.executable, str(tpl), str(ex), "--dry-run"], capture_output=True, text=True, check=True)
    out = json.loads(p.stdout)
    assert out["timeline_guard_ok"] is True
    assert out["frame_count"] == 324
    print("[PASS] test_multishot_template_dry_run")


def test_audio_anatomy_real_wav_and_cut_to_picture():
    sample_wav = ROOT.parent / "clico-interview/assets/audio/v6_petcam_shatter_dog_dj.wav"
    if not sample_wav.is_file():
        print("[SKIP] test_audio_anatomy_real_wav_and_cut_to_picture (sample wav missing)")
        return
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        rep, mono, sr = audio_anatomy.analyze_audio(sample_wav)
        assert rep["duration_s"] > 5.0
        assert rep["lufs"] is not None
        png = audio_anatomy.render_anatomy_plot(rep, mono, sr, td_p / "anatomy.png")
        assert png.is_file() and png.stat().st_size > 10_000

        cuts = [
            {"src_t0": 0.2, "src_t1": 2.2, "label": "intro"},
            {"src_t0": 3.2, "src_t1": 6.2, "label": "drop", "gain": 1.05},
        ]
        res = audio_anatomy.cut_audio_to_shots(
            sample_wav,
            cuts,
            td_p / "cut_master.wav",
            out_mp3=td_p / "cut_master.mp3",
            target_lufs=-14.0,
        )
        assert pathlib.Path(res["out_wav"]).is_file()
        assert pathlib.Path(res["out_mp3"]).is_file()
        assert 4.8 <= res["duration_s"] <= 5.1
        assert -15.5 <= res["lufs"] <= -12.5, f"LUFS out of range: {res['lufs']}"
    print("[PASS] test_audio_anatomy_real_wav_and_cut_to_picture")


def test_ace_step_pro_job_validation():
    ok_job = ace_step_pro.build_job(
        filename="test.flac",
        caption="90s boom bap rap battle beat",
        lyrics="[Verse]\nMic check one two",
        instrumental=False,
        vocal_language="en",
        bpm=94,
        keyscale="C minor",
    )
    assert ok_job["thinking"] is True
    assert ok_job["shift"] == 3.0
    assert ok_job["duration"] == 30.0
    assert ok_job["audio_format"] == "flac"

    for bad_kw in (
        dict(filename="a.flac", caption="x", thinking=False),
        dict(filename="a.flac", caption="x", shift=1.0),
        dict(filename="a.flac", caption="x", duration=12.0),
        dict(filename="a.flac", caption="x", instrumental=False, lyrics="yo"),
    ):
        try:
            ace_step_pro.build_job(**bad_kw)
            raise AssertionError(f"Expected ValueError for {bad_kw}")
        except ValueError:
            pass
    print("[PASS] test_ace_step_pro_job_validation")


def test_audio_bank_and_champions_integrity():
    champ = json.loads((HERE / "champions.json").read_text(encoding="utf-8"))
    assert champ["schema_version"] == "2.2"
    assert "6_ai_multishot_video_agent_pipeline" in champ["layer3_equal_toolbox_menu"]
    assert champ["layer1_physical_floor_gates"]["min_playback_rate"] == 0.92
    assert champ["layer1_physical_floor_gates"]["max_rewind_or_loop_s"] == 0.4

    catalog = ROOT / "reference/audio_bank/catalog.json"
    if not catalog.is_file():
        print("[SKIP] optional audio bank not packaged, champions checks passed")
        return
    bank = json.loads(catalog.read_text(encoding="utf-8"))
    assert bank["ace_step_default_recipe"]["lm"] == "acestep-5Hz-lm-1.7B"
    assert bank["ace_step_default_recipe"]["shift"] == 3.0
    assert len(bank["tracks"]) >= 8
    print("[PASS] test_audio_bank_and_champions_integrity")


def test_visual_ecg_real_sample():
    sample_mp4 = ROOT / "b-vibe/b002-3am-anxiety-switch/out/b002_3am_switch_preview.mp4"
    if not sample_mp4.is_file():
        print("[SKIP] test_visual_ecg_real_sample (sample mp4 missing)")
        return
    with tempfile.TemporaryDirectory() as td:
        res = visual_ecg.extract_visual_ecg(sample_mp4)
        assert res["visual_ecg_score"] >= 80.0
        assert "HEALTHY_DYNAMIC" in res["diagnosis"]
        png = visual_ecg.render_ecg_monitor_png(res, pathlib.Path(td) / "ecg.png")
        assert png.is_file() and png.stat().st_size > 15_000
    print("[PASS] test_visual_ecg_real_sample")


if __name__ == "__main__":
    test_timeline_guard_passes_realtime_and_short_freeze()
    test_timeline_guard_blocks_clico_v7_slowmo()
    test_timeline_guard_blocks_clico_v8_loop_and_rewind()
    test_shotlist_gate_pass_and_blocks()
    test_multishot_template_dry_run()
    test_audio_anatomy_real_wav_and_cut_to_picture()
    test_ace_step_pro_job_validation()
    test_audio_bank_and_champions_integrity()
    test_visual_ecg_real_sample()
    print("ALL V5.2 UPGRADE TESTS PASSED")
