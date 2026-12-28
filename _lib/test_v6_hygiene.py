"""V6 Anti-Accretion Ratchet & Unshackled Gate Tests (_lib/test_v6_hygiene.py)."""
from __future__ import annotations

import json
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import audio_anatomy  # noqa: E402
import design_genesis  # noqa: E402
import repo_hygiene  # noqa: E402
import shotlist_gate  # noqa: E402
import visual_ecg  # noqa: E402


def test_real_repo_hygiene_passes():
    rep = repo_hygiene.check_repo_hygiene(ROOT)
    assert rep["ok"], f"repo_hygiene failed on real repo: {rep['errors']}"
    assert rep["total_boot_bytes"] < 8000, f"boot too large: {rep['total_boot_bytes']}"
    assert rep["root_sops"] == ["MASTER_DIRECTOR_SOP.md"]
    print(f"[PASS] test_real_repo_hygiene_passes (total_boot_bytes={rep['total_boot_bytes']})")


def test_repo_hygiene_blocks_bloat_poison_and_sprawl():
    with tempfile.TemporaryDirectory() as td:
        r = pathlib.Path(td)
        agents_txt = "# rules\nUse Persona 5 style and chase ECG 100!\n" + ("line\n" * 50)
        (r / "AGENTS.md").write_text(agents_txt, encoding="utf-8")
        (r / "GEMINI.md").write_text(agents_txt, encoding="utf-8")
        (r / "CLAUDE.md").write_text("ok\n", encoding="utf-8")
        (r / "MASTER_DIRECTOR_SOP.md").write_text("stub\n", encoding="utf-8")
        (r / "SOP_V7_EXTRA.md").write_text("sprawl\n", encoding="utf-8")
        (r / "制作进度.md").write_text("用波普漫画和 WallAndGap\n", encoding="utf-8")
        rep = repo_hygiene.check_repo_hygiene(r)
        assert not rep["ok"]
        joined = "\n".join(rep["errors"])
        assert "lines > budget" in joined
        assert "Persona 5" in joined
        assert "ECG 100" in joined
        assert "WallAndGap" in joined
        assert "duplicates AGENTS.md" in joined
        assert "root SOP sprawl" in joined
    print("[PASS] test_repo_hygiene_blocks_bloat_poison_and_sprawl")


def test_boot_regressions_in_isolation():
    with tempfile.TemporaryDirectory() as td:
        r = pathlib.Path(td) / "work/ai-video"
        for name in repo_hygiene.BUDGETS:
            (r / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, r / name)
        (r / "../../AGENTS.md").write_text("ai-video/AGENTS.md")
        win = pathlib.Path(td)
        (win / "ai-video-handoff.md").write_text(r"E:\tools\ai-video-b-handoff.md")
        handoff = win / "ai-video-b-handoff.md"
        shutil.copyfile(r / "b-vibe/README.md", handoff)
        assert repo_hygiene.check_repo_hygiene(r, handoff_dir=win)["ok"]
        handoff.write_text("stale")
        assert not repo_hygiene.check_repo_hygiene(r, handoff_dir=win)["ok"]
        for name, text in [
            ("AGENTS.md", None), ("AGENTS.md", ""),
            ("GEMINI.md", "[AGENTS.md](archive_sops/old.md)"),
            ("CLAUDE.md", "[AGENTS.md](AGENTS.md)\n追加规则"),
            ("制作进度.md", "状态\n" * 51),
            ("docs/CREATIVE_PROTOCOLS.md", "x" * 100_000),
            ("../../AGENTS.md", "x" * 100_000),
            ("b-vibe/README.md", "Persona 5"),
        ]:
            path = r / name
            original = path.read_bytes()
            if text is None:
                path.rename(r / "omitted")
            else:
                path.write_text(text, encoding="utf-8")
            rep = repo_hygiene.check_repo_hygiene(r)
            assert not rep["ok"] and any(name in e for e in rep["errors"]), (name, rep)
            path.write_bytes(original)
    print("[PASS] test_boot_regressions_in_isolation")


def test_audio_anatomy_snap_fixes_kitchen_cut():
    groove = ROOT / "_lib/showcase/out/directions/groove.wav"
    if groove.is_file():
        rep, _, _ = audio_anatomy.analyze_audio(groove)
    else:
        rep = {"duration_s": 5.0, "drop_candidates": [{"t": 1.00}, {"t": 3.02}]}
    snapped = audio_anatomy.snap_cuts_to_drops(rep, [2.5, 2.5], tolerance_s=0.70)
    assert snapped["cuts"][0]["snapped"] is True
    assert abs(snapped["boundaries_s"][1] - 3.02) < 0.08, f"unexpected snap: {snapped}"
    print(f"[PASS] test_audio_anatomy_snap_fixes_kitchen_cut (2.50s -> {snapped['boundaries_s'][1]}s)")


def test_shotlist_gate_allows_burst_and_long_take_but_blocks_slowmo():
    sl = {
        "project_id": "v6_flex_rhythm",
        "aspect_ratio": "9:16",
        "shots": [
            {
                "shot_id": "S1_burst",
                "t0": 0.0,
                "t1": 0.5,
                "shot_mode": "burst",
                "scene_id": "a",
                "shot_size": "ECU",
                "subject_action": "finger slaps timer button",
                "video_model": "live_action",
                "src_clip_duration_s": 0.6,
            },
            {
                "shot_id": "S2_long_take_ok",
                "t0": 0.5,
                "t1": 7.0,
                "shot_mode": "long_take",
                "scene_id": "b",
                "shot_size": "WS",
                "subject_action": "unbroken camera push through crowded dock toward lone boat",
                "video_model": "live_action",
                "src_clip_duration_s": 6.8,
            },
        ],
    }
    ok_rep = shotlist_gate.validate_shotlist(sl)
    assert ok_rep["ok"], f"expected burst+long_take to pass: {ok_rep['errors']}"

    sl["shots"][1]["src_clip_duration_s"] = 3.0  # 3.0s clip stretched to 6.5s = 0.46x slow-mo!
    bad_rep = shotlist_gate.validate_shotlist(sl)
    assert not bad_rep["ok"] and any("SLOW-MO" in e for e in bad_rep["errors"])
    print("[PASS] test_shotlist_gate_allows_burst_and_long_take_but_blocks_slowmo")


def test_design_genesis_flex_aesthetics():
    ep = {
        "design_system": {
            "mode": "adaptive",
            "world_metaphor": "拥挤港口微缩模型",
            "palette": {
                "bg": "#efe8d8",
                "ink": "#1a1a1a",
                "semantic_colors": {"a": "#e11", "b": "#15e", "c": "#eb0", "d": "#0a6", "e": "#82e"},
            },
            "invariants": {
                "flex_aesthetics": True,
                "min_whitespace_ratio": 0.25,
                "max_focal_groups": 5,
            },
            "story_primitives": [
                {"entity": "货船", "physical_action": "排队堵死拱桥"},
                {"entity": "孤帆", "physical_action": "贴水面滑出"},
                {"entity": "水波", "physical_action": "向外扩散拉长"},
            ],
        }
    }
    res = design_genesis.audit_design_system(ep)
    assert res["ok"], f"expected flex_aesthetics to allow collage palette: {res['errors']}"
    assert len(res["warnings"]) >= 3
    print("[PASS] test_design_genesis_flex_aesthetics")


def test_visual_ecg_marked_advisory():
    sample_mp4 = ROOT / "b-vibe/b002-3am-anxiety-switch/out/b002_3am_switch_preview.mp4"
    if not sample_mp4.is_file():
        print("[SKIP] test_visual_ecg_marked_advisory (sample mp4 missing)")
        return
    res = visual_ecg.extract_visual_ecg(sample_mp4)
    assert res.get("is_advisory") is True
    assert "ECG 100.0" in res.get("advisory_note", "")
    print("[PASS] test_visual_ecg_marked_advisory")


if __name__ == "__main__":
    test_real_repo_hygiene_passes()
    test_repo_hygiene_blocks_bloat_poison_and_sprawl()
    test_boot_regressions_in_isolation()
    test_audio_anatomy_snap_fixes_kitchen_cut()
    test_shotlist_gate_allows_burst_and_long_take_but_blocks_slowmo()
    test_design_genesis_flex_aesthetics()
    test_visual_ecg_marked_advisory()
    print("ALL V6 HYGIENE & UNSHACKLE TESTS PASSED")
