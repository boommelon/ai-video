"""Phase 1 V4 architecture regression & unit tests."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from profiles.loader import list_profiles, load_profile, validate_profile  # noqa: E402
import plan_gate  # noqa: E402
import stock_broll  # noqa: E402


def test_profile_loader():
    profs = list_profiles()
    assert "vox_cxy" in profs, f"vox_cxy missing from {profs}"
    cfg = load_profile("vox_cxy")
    assert validate_profile(cfg) == []
    assert cfg["pacing"]["cuts_per_min"] == [3.0, 10.0]
    assert cfg["pacing"]["v_static_ratio"] == [0.25, 0.45]
    assert cfg["pacing"]["chapter_card_s"] == 2.0
    assert cfg["safety_redlines"]["enforce_legacy_3s_first_cut"] is False
    assert len(cfg["narrative"]["forbidden_categories"]) == 6
    print("[PASS] test_profile_loader")


def test_plan_gate_legacy_compat():
    tpl = plan_gate.template()
    errs, tips = plan_gate.review({}, tpl)
    assert errs, "blank legacy template should report missing fields"
    print("[PASS] test_plan_gate_legacy_compat")


def test_default_plan_gate():
    ep = {"scenes": [{"t0": t, "motion": "static", "visual_type": "text_card", "shot_size": "CU"}
                     for t in range(4)]}
    report = plan_gate.pre_render_gate(ep)
    assert report["ok"] and not report["warnings"] and not report["layer1_slideshow_risk"]["blocked"]
    assert not plan_gate.pre_render_gate(ep, profile="vox_cxy")["ok"]
    assert not plan_gate.pre_render_gate({})["ok"]
    ep["cues"] = [{"t0": 7.0, "text": "声音和画面错开"}]
    assert not plan_gate.pre_render_gate(ep)["ok"]
    print("[PASS] test_default_plan_gate")


def test_plan_gate_v4_pass_and_block():
    good_ep = {
        "durationSec": 30.0,
        "scene_plan": [
            {
                "t0": 0.0,
                "t1": 8.0,
                "visual_type": "dimmed_broll_opener",
                "metaphor": "receipt_line_print_strike",
                "shot_size": "wide",
                "motion": "gentle_growth",
                "shot_intent": "introduce billing pain point with live receipt lines",
                "on_screen_text": "为什么额度总在半夜断掉？",
                "has_pause_window": True,
                "cut_during_pause": False,
                "beats": [0.0, 2.5, 5.0],
            },
            {
                "t0": 8.0,
                "t1": 10.0,
                "visual_type": "chapter_card",
                "metaphor": "dark_chapter_card",
                "shot_size": "full",
                "motion": "glide",
                "shot_intent": "2s breath divider into实测账单",
                "on_screen_text": "01 实测账单",
                "beats": [8.0],
            },
            {
                "t0": 10.0,
                "t1": 20.0,
                "visual_type": "evidence_clipping",
                "metaphor": "paper_clipping_highlighter",
                "shot_size": "closeup",
                "motion": "handcrafted_12fps",
                "shot_intent": "highlight quota reset window from real log",
                "on_screen_text": "连续 30 天实测日志",
                "beats": [10.0, 14.0, 18.0],
            },
            {
                "t0": 20.0,
                "t1": 30.0,
                "visual_type": "terminal_proof",
                "metaphor": "real_terminal_command_stream",
                "shot_size": "medium",
                "motion": "pagecam_zoom",
                "shot_intent": "verify automatic relay switch in terminal",
                "on_screen_text": "三套模型自动接力",
                "beats": [20.0, 24.0, 28.0],
            },
        ],
        "audio": {
            "cues": [
                {"id": "c1", "t0": 0.2, "t1": 3.0, "text": "你有没有算过，半夜卡死一次亏多少？"},
                {"id": "c2", "t0": 5.2, "t1": 8.0, "text": "我拉出自己三十天的账单看了一眼。"},
                {"id": "c3", "t0": 10.3, "t1": 14.0, "text": "原来问题不在模型贵，而在切换断档。"},
                {"id": "c4", "t0": 20.4, "t1": 24.0, "text": "所以我做了自动接力。"},
                {"id": "c5", "t0": 27.5, "t1": 29.5, "text": "跑满一晚零中断。"},
            ]
        },
    }
    res_ok = plan_gate.pre_render_gate(good_ep, profile="vox_cxy")
    assert res_ok["ok"], f"expected compliant episode to pass, got: {res_ok['errors']}"
    assert res_ok["layer1_slideshow_risk"]["score"] < 4.0

    bad_ep = {
        "durationSec": 25.0,
        "scene_plan": [
            {
                "t0": 0.0,
                "t1": 12.0,
                "visual_type": "css_card",
                "shot_size": "medium",
                "motion": "static",
                "on_screen_text": "毛玻璃面板 科技感卡片",
                "has_pause_window": True,
                "cut_during_pause": True,
            },
            {
                "t0": 12.0,
                "t1": 25.0,
                "visual_type": "css_card",
                "shot_size": "medium",
                "motion": "static",
                "on_screen_text": "赛博霓虹 现代UI",
            },
        ],
        "audio": {
            "cues": [
                {"id": "b1", "t0": 0.5, "t1": 4.0, "text": "哈喽大家好！保姆级教程来了，RAG、MCP、LLM、GPU 炸裂封神！"},
                {"id": "b2", "t0": 8.0, "t1": 10.0, "text": "这段旁白离最近视觉地标偏差很大"},
            ]
        },
    }
    res_bad = plan_gate.pre_render_gate(bad_ep, profile="vox_cxy")
    assert not res_bad["ok"], "expected bad PPT + banned words episode to be blocked"
    joined = "\n".join(res_bad["errors"])
    assert "slideshow_risk" in joined
    assert "营销干货承诺" in joined
    assert "情绪轰炸词" in joined
    assert "废话开场" in joined
    assert "前15秒术语轰炸" in joined
    assert "X_pause_visual_shift" in joined
    assert "off by" in joined
    print("[PASS] test_plan_gate_v4_pass_and_block")


class _MockSource(stock_broll.StockSource):
    name = "mock_cc0"

    def search(self, query: str, limit: int = 5, orientation: str = "landscape"):
        return [
            stock_broll.StockCandidate(
                clip_id=stock_broll.stable_clip_id(self.name, "001"),
                source=self.name,
                source_id="001",
                title="Desk Night Lamp",
                download_url="https://example.invalid/desk.mp4",
                source_url="https://example.invalid/details/001",
                creator="CC0 Author",
                license="CC0 1.0",
                media_type="video",
                width=1920,
                height=1080,
                duration_s=12.0,
                query=query,
            )
        ]

    def download(self, candidate: stock_broll.StockCandidate, out_path: pathlib.Path) -> pathlib.Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"FAKE_MP4_BYTES")
        return out_path


def test_stock_broll_ledger_and_attribution():
    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        pool = stock_broll.StockPool(pool_dir=td_path / "pool", sources=[_MockSource()])
        hits = pool.search("night desk", limit=3)
        assert len(hits) == 1
        rec1 = pool.fetch(hits[0])
        assert pathlib.Path(rec1["local_path"]).is_file()
        # Second fetch should deduplicate without appending duplicate ledger entry
        rec2 = pool.fetch(hits[0])
        assert rec1["clip_id"] == rec2["clip_id"]
        assert len(pool.read_ledger()) == 1

        ep_file = td_path / "episode.json"
        ep_file.write_text(json.dumps({"id": "ep_test"}), encoding="utf-8")
        credits = pool.sync_attribution_to_episode(ep_file, [rec1["clip_id"]])
        assert len(credits) == 1 and credits[0]["license"] == "CC0 1.0"
        ep_after = json.loads(ep_file.read_text(encoding="utf-8"))
        assert ep_after["attribution"][0]["source_url"] == "https://example.invalid/details/001"
    print("[PASS] test_stock_broll_ledger_and_attribution")


def test_audit_v3_dual_profile():
    sample_mp4 = HERE.parent / "017-v2/out/017-v2.mp4"
    if not sample_mp4.is_file():
        print("[SKIP] test_audit_v3_dual_profile (017-v2.mp4 not present)")
        return
    py = sys.executable
    # 1) Legacy a_line_16x9 still works identically
    p_leg = subprocess.run(
        [py, str(HERE / "audit_v3.py"), str(sample_mp4), "--profile", "a_line_16x9", "--strict", "--skip-asr"],
        capture_output=True, text=True,
    )
    assert p_leg.returncode == 0, f"legacy a_line_16x9 regressed:\n{p_leg.stdout}\n{p_leg.stderr}"

    # 2) New V4 vox_cxy genre profile passes Tier 1 safety and reports genre_profile sweet-spots
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        out_json = tf.name
    p_v4 = subprocess.run(
        [py, str(HERE / "audit_v3.py"), str(sample_mp4), "--profile", "vox_cxy", "--strict", "--skip-asr", "--out", out_json],
        capture_output=True, text=True,
    )
    assert p_v4.returncode == 0, f"vox_cxy profile failed:\n{p_v4.stdout}\n{p_v4.stderr}"
    rep = json.loads(pathlib.Path(out_json).read_text(encoding="utf-8"))
    pathlib.Path(out_json).unlink(missing_ok=True)
    assert rep["cluster_label"] == "genre:vox_cxy"
    safety_metrics = {c["metric"] for c in rep["safety_checks"]}
    assert "first_cut_t" not in safety_metrics, "legacy 3s first_cut_t should NOT be in vox_cxy Tier 1 safety"
    genre_metrics = {c["metric"] for c in rep["bucket_checks"] if c.get("tier") == "genre_profile"}
    assert {"cuts_per_min", "v_static_ratio", "first_cut_t"}.issubset(genre_metrics)
    print(f"[PASS] test_audit_v3_dual_profile ({p_v4.stdout.splitlines()[0]})")


if __name__ == "__main__":
    test_profile_loader()
    test_plan_gate_legacy_compat()
    test_default_plan_gate()
    test_plan_gate_v4_pass_and_block()
    test_stock_broll_ledger_and_attribution()
    test_audit_v3_dual_profile()
    print("ALL PHASE 1 V4 TESTS PASSED")
