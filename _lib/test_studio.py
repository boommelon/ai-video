#!/usr/bin/env python3
"""Regression & safety tests for _lib/studio.py, _lib/publish_waymark.py, and _lib/audit_v3.py."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import studio  # noqa: E402
import publish_waymark as PW  # noqa: E402


def synthetic_review(run, card, beats, revision=1, by="owner"):
    """Build local byte fixtures only. No renderer, account or real approval."""
    from vibe_preview import inspect_run

    for folder in ("src", "shots", "renders"):
        (run / folder).mkdir(parents=True, exist_ok=True)
    studio.write_json(run / "selected.json", {"by": by, "card": card})
    studio.write_json(run / "storyboard.json", {
        "id": card["id"], "theme": card["theme"], "revision": revision, "beats": beats,
    })
    for beat in beats:
        (run / "src" / (beat["shot_id"] + ".tsx")).write_bytes(b"export const Draft = () => null;")
    plan = inspect_run(run)
    shots = {}
    for name, shot in plan.shots.items():
        path = run / "shots" / (name + ".mp4")
        path.write_bytes(name.encode())
        shots[name] = {"source": shot.source, "contract": shot.contract, "frames": shot.frames,
                       "file": path.relative_to(run).as_posix(), "sha256": studio.sha256_file(path)}
    draft = run / "renders" / "draft.mp4"
    draft.write_bytes(b"synthetic draft")
    studio.write_json(run / "preview.json", {
        **plan.manifest(shots), "file": "renders/draft.mp4", "sha256": studio.sha256_file(draft),
    })
    studio.write_json(run / "review.json", {
        **inspect_run(run).review_key(), "decision": "pass", "reviewer": "owner", "note": "synthetic test",
    })


def record_render(proj):
    ep = studio.load_episode(proj)
    sheet = proj / "check" / f"final_sheet_{ep['id']}.jpg"
    sheet.write_bytes(b"test sheet")
    studio.save_stage(proj, "render", dict(status="done", src_sha=studio._src_tree_sha(proj),
                      mp4_sha=studio.sha256_file(proj / ep["output_mp4"]), sheet_sha=studio.sha256_file(sheet)))


class StudioPipelineTests(unittest.TestCase):
    def test_strict_ppt(self):
        from audit_v3 import ppt_checks
        f = dict(v_static_ratio=.60, v_max_static_run=10., first_cut_t=3., v_scene_diversity=.25,
                 stage_fully_still_ratio=.26, micro_flicker_per_min=3., macro_stage_shift_per_min=2.)
        def failed(x):
            return [c["metric"] for c in ppt_checks(x,"a_line_16x9",True) if not c["ok"]]
        self.assertEqual(failed(f), [])
        measured_017 = dict(v_static_ratio=.918918918918919, v_max_static_run=20.,
                            first_cut_t=27., v_scene_diversity=.11360064148902893,
                            stage_fully_still_ratio=0.7331, micro_flicker_per_min=.81,
                            macro_stage_shift_per_min=7.27)
        self.assertEqual(failed(measured_017), ["v_static_ratio", "v_max_static_run",
                                               "first_cut_t", "v_scene_diversity"])
        for k,v in dict(v_static_ratio=.919, v_max_static_run=10.01, first_cut_t=3.01, v_scene_diversity=.249).items():
            self.assertEqual(failed({**f,k:v}),[k])
        self.assertEqual(failed(dict(f,micro_flicker_per_min=3.1)),["stage_frozen_micro_flicker"])
        self.assertEqual(len(failed({})),5)
        self.assertFalse(ppt_checks({}, "b_line_9x16", True))
        self.assertFalse(ppt_checks({}, "a_line_16x9", False))

    def test_evidence(self):
        from design_genesis import audit_design_system
        p = dict(entity="EvidenceVS",physical_action="左右实拍对照",card=True)
        ds = dict(mode="adaptive",story_primitives=[p]*3)
        self.assertIn("禁止卡片", str(audit_design_system(dict(design_system=ds))["errors"]))

    def test_init_and_status(self):
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "014-demo"
            res = studio.cmd_init(proj, "A", "014_demo", "测试 A 线期次")
            self.assertTrue(res["ok"])
            ep = studio.load_episode(proj)
            self.assertEqual(ep["width"], 1920)
            self.assertEqual(ep["height"], 1080)
            self.assertEqual(ep["audit_profile"], "tier1_only")
            self.assertFalse(studio.camera_enabled(ep))
            self.assertTrue(studio.camera_enabled(dict(ep, camera=True)))
            st = studio.cmd_status(proj)
            self.assertEqual(st["next"]["stage"], "render")

    def test_promote_blocks_fixture_and_allows_owner_pass(self):
        with tempfile.TemporaryDirectory() as td:
            tdp = pathlib.Path(td)
            run_dir = tdp / "vibe_run"
            proj = tdp / "b002-prod"
            card = {"id": "b002-bird", "title": "纸鸟", "theme": "松手"}
            beats = [{"shot_id": "hook", "start_s": 0.0, "end_s": 2.0, "action": "抬翅"}]
            synthetic_review(run_dir, card, beats, by="engineering-fixture")
            with self.assertRaises(ValueError):
                studio.cmd_promote(proj, run_dir)

            synthetic_review(run_dir, card, beats)
            # Neither stale footage, modified source nor metadata-only records may promote.
            for path in ("renders/draft.mp4", "shots/hook.mp4", "src/hook.tsx", "preview.json"):
                with self.subTest(path=path):
                    target = run_dir / path
                    original = target.read_bytes()
                    target.write_bytes(b'{"revision":1}' if path.endswith(".json") else b"changed")
                    with self.assertRaises(ValueError):
                        studio.cmd_promote(proj, run_dir)
                    self.assertFalse(proj.exists())
                    target.write_bytes(original)
            (run_dir / "src" / "rejected.tsx").write_bytes(b"other draft")
            res = studio.cmd_promote(proj, run_dir)
            self.assertEqual(res["shots_copied"], 1)
            self.assertFalse((proj / "src/roughcut_shots/rejected.tsx").exists())
            ep = studio.load_episode(tdp / "b002-prod")
            self.assertEqual(ep["design_mode"], "blank")
            self.assertNotIn("style", ep)
            self.assertEqual(ep["audio"]["target_dur_s"], 2.0)
            self.assertEqual(ep["visual_beats"][0]["action"], "抬翅")
            self.assertTrue((tdp / "b002-prod" / "src" / "roughcut_shots" / "hook.tsx").is_file())

    def test_publish_preflight_blocks_xhs_aspect_mismatch_and_banned_terms(self):
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "ep_check"
            studio.cmd_init(proj, "A", "ep_check", "测试横屏防裁切")
            (proj / "out" / "ep_check.mp4").write_bytes(b"fake-mp4")
            # Deliberately put a 3:4 vertical cover for a 16:9 horizontal video
            Image.new("RGB", (1080, 1440), (240, 240, 240)).save(proj / "out" / "cover_ep_check_xhs_3x4.jpg")
            ep = studio.load_episode(proj)
            ep["publish"]["xhs"]["body"] = "需要代部署直接加微信号123456"
            studio.write_json(proj / "episode.json", ep)

            chk = PW.preflight_check(proj, "xhs")
            self.assertFalse(chk["ok"])
            joined = " ".join(chk["errors"])
            self.assertIn("Cover aspect mismatch", joined)
            self.assertIn("XHS anti-ban guard", joined)

            # Fix cover to 16:9 and clean copy -> passes
            (proj / "out" / "cover_ep_check_xhs_3x4.jpg").unlink()
            Image.new("RGB", (1920, 1080), (240, 240, 240)).save(proj / "out" / "cover_ep_check_xhs_16x9.jpg")
            ep["publish"]["xhs"]["body"] = "完整避坑清单放评论区，欢迎交流。"
            studio.write_json(proj / "episode.json", ep)
            orphan = PW.preflight_check(proj, "xhs")
            self.assertFalse(orphan["ok"])
            self.assertIn("stale Studio render", str(orphan["blocking_checks"]))
            record_render(proj)
            chk2 = PW.preflight_check(proj, "xhs")
            self.assertTrue(chk2["ok"])

    def test_style_anti_collision_and_sync(self):
        import style_packs as SP

        with tempfile.TemporaryDirectory() as td:
            tdp = pathlib.Path(td)
            hist = tdp / "recipe_history.json"
            # Simulate previous episode using daylight_bento
            SP.record_style_history("013_prev", "双机部署对比方案", "daylight_bento", "16:9", history_path=hist)

            proj = tdp / "014_next"
            res = studio.cmd_init(proj, "A", "014_next", "代码自动化视频生产线部署对比", design="preset", history_path=hist)
            # Must NOT collide with previous episode's daylight_bento
            self.assertNotEqual(res["style"], "daylight_bento")
            self.assertEqual(res["last_used_preset"], "daylight_bento")
            ep = studio.load_episode(proj)
            self.assertEqual(ep["style"]["preset"], res["style"])
            self.assertEqual(ep["audio"]["bgm_style"], ep["style"]["bgm_style"])
            self.assertEqual(ep["cover"]["theme"], ep["style"]["cover_theme"])

            # Switching style via cmd_style syncs audio + cover automatically
            sw = studio.cmd_style(proj, set_preset="editorial_neopop", history_path=hist)
            self.assertTrue(sw["ok"])
            ep2 = studio.load_episode(proj)
            self.assertEqual(ep2["style"]["preset"], "editorial_neopop")
            self.assertEqual(ep2["audio"]["bgm_style"], "neopop_groove")
            self.assertEqual(ep2["audio"]["bpm"], 94.0)
            self.assertEqual(ep2["cover"]["theme"], "neopop")

    def test_multi_platform_compliance_and_story_check(self):
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "ep_multi"
            studio.cmd_init(proj, "A", "ep_multi", "多平台防封测试")
            (proj / "out" / "ep_multi.mp4").write_bytes(b"fake-mp4")
            Image.new("RGB", (1920, 1080), (240, 240, 240)).save(proj / "out" / "cover_ep_multi_bili_16x9.jpg")
            ep = studio.load_episode(proj)
            ep["publish"]["bilibili"]["desc"] = "B站和小红书草稿自动填好，最狠的是零剪映！"
            ep["tts"]["chunks"] = [{"id": "01_hook", "text": "昨天发视频翻车了，折腾三小时重做。", "gap_after": 0.35}]
            studio.write_json(proj / "episode.json", ep)

            record_render(proj)
            # Auto-derived zhihu/kuaishou/youtube copies scrub cross-platform names and superlatives
            for plat in ("zhihu", "kuaishou", "youtube"):
                chk = PW.preflight_check(proj, plat)
                self.assertTrue(chk["ok"], f"{plat} failed: {chk}")
                self.assertTrue(chk["ai_disclosure_hint"])
                self.assertEqual(chk["derived_from"], "bilibili")

            # Explicit zhihu copy containing cross-platform mention must be blocked
            ep["publish"]["zhihu"] = {"title": "测试标题", "body": "去小红书看完整版", "tags": ["AI"]}
            studio.write_json(proj / "episode.json", ep)
            chk_bad = PW.preflight_check(proj, "zhihu")
            self.assertFalse(chk_bad["ok"])
            self.assertIn("cross-platform", " ".join(chk_bad["errors"]))

            # story-check surfaces the zhihu error
            sc = studio.cmd_story_check(proj)
            self.assertFalse(sc["ok"])
            self.assertEqual(sc["chunks"], 1)

    def test_narrative_template_routing_and_switch(self):
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "015_cost"
            res = studio.cmd_init(proj, "A", "015_cost", "花30块让家里显卡24小时省下九成算力月租", design="preset")
            self.assertEqual(res["narrative"], "ledger_reversal")
            ep = studio.load_episode(proj)
            self.assertEqual(ep["narrative"]["template"], "ledger_reversal")
            self.assertEqual(len(ep["narrative"]["beats"]), 5)

            sw = studio.cmd_narrative(proj, set_template="vox_evidence")
            self.assertTrue(sw["ok"])
            ep2 = studio.load_episode(proj)
            self.assertEqual(ep2["narrative"]["template"], "vox_evidence")

    def test_narrative_signals_and_explicit_strict_checks(self):
        with tempfile.TemporaryDirectory() as td:
            # 1. Old 013/014-style bad script: jargon overload + listicle + zero turns + long CTA
            bad_proj = pathlib.Path(td) / "bad_ep"
            studio.cmd_init(bad_proj, "A", "bad_ep", "自动化工具部署方案")
            ep_bad = studio.load_episode(bad_proj)
            ep_bad["tts"]["chunks"] = [
                {"id": "01", "text": "用轻量云机配加密隧道和虚拟局域网，通过密钥穿透调用本地API和Docker容器。", "gap_after": 0.25},
                {"id": "02", "text": "第一步配置服务器环境，第二步安装脚本依赖，第三步运行自动化工具完成任务。", "gap_after": 0.25},
                {"id": "03", "text": "这套方案每天自动运行，可以帮你省下很多时间，效率提升非常明显。", "gap_after": 0.25},
                {"id": "04", "text": "整套架构和避坑清单放评论区了，想要同款环境也可以找我交流，记得点个关注。", "gap_after": 0.30},
            ]
            studio.write_json(bad_proj / "episode.json", ep_bad)
            advisory = studio.cmd_story_check(bad_proj)
            self.assertTrue(advisory["ok"], advisory)
            self.assertIn("listicle", str(advisory["warnings"]).lower())
            self.assertEqual(advisory["narrative_metrics"]["turn_chunks"], 0)
            self.assertNotIn("zero cognitive turns", str(advisory["warnings"]).lower())
            ep_bad["narrative"] = {"strict": True}
            studio.write_json(bad_proj / "episode.json", ep_bad)
            sc_bad = studio.cmd_story_check(bad_proj)
            self.assertFalse(sc_bad["ok"])
            err_blob = " ".join(sc_bad["errors"])
            self.assertIn("jargon", err_blob.lower())
            self.assertIn("listicle", err_blob.lower())
            self.assertIn("zero cognitive turns", err_blob.lower())
            self.assertIn("cta", err_blob.lower())

            # 2. Rewritten 013 ledger_reversal script: passes Gate 1 cleanly
            good_proj = pathlib.Path(td) / "good_ep"
            studio.cmd_init(good_proj, "A", "good_ep", "花30块盘活家里显卡省下九成算力月租", narrative="ledger_reversal")
            ep_good = studio.load_episode(good_proj)
            ep_good["tts"]["chunks"] = [
                {
                    "id": "01",
                    "role": "hook_stakes",
                    "text": "你现在看到的这条视频，配音、剪辑加渲染，是我昨晚在地铁上发了一句话，家里吃灰的笔记本自己干完的，一个月不到三十块。",
                    "gap_after": 0.30,
                },
                {
                    "id": "02",
                    "role": "naive_trap",
                    "text": "按常理，想让电脑全天候替你干重活，你得包月租一台云端显卡，动辄一两千；要是省钱只靠家里电脑，人一出门锁屏就失联。",
                    "gap_after": 0.45,
                },
                {
                    "id": "03",
                    "role": "pivot_insight",
                    "text": "但你其实根本不用花冤枉钱租显卡。把站岗接单和卖力干活拆开就行：花三十块租台小服务器当门卫，再通过私人暗号叫醒家里显卡。",
                    "gap_after": 0.40,
                },
                {
                    "id": "04",
                    "role": "proof_climax",
                    "text": "真正离谱的是，它不只干一件事。看我昨晚的真实记录：凌晨两点自动巡逻发邮件，早上八点把这条片子的配音配乐全在本地跑完，一分额外费用没花。",
                    "gap_after": 0.30,
                },
                {
                    "id": "05",
                    "role": "payoff_loop",
                    "text": "算下来，不到三十块盘活了家里最贵的闲置电脑，省下九成冤枉钱。下次别急着交月租，先让桌子上的笔记本替你上夜班。",
                    "gap_after": 0.30,
                },
            ]
            studio.write_json(good_proj / "episode.json", ep_good)
            sc_good = studio.cmd_story_check(good_proj)
            self.assertTrue(sc_good["ok"], f"Expected pass, got errors: {sc_good['errors']}")
            self.assertEqual(sc_good["narrative_metrics"]["listicle_count"], 0)
            self.assertEqual(sc_good["narrative_metrics"]["jargon_15s"], 0)
            self.assertGreaterEqual(sc_good["narrative_metrics"]["turn_chunks"], 2)
            self.assertEqual(sc_good["narrative_metrics"]["end_cta_ratio"], 0.0)

    def test_prosody_director_and_visual_beat_gate(self):
        # 1. Verify PROSODY_PROFILES resolution
        import narrative_templates as NT
        tts_cfg = {"instruct": "default", "speed": 1.0}
        inst_fast, sp_fast, gap_fast = NT.resolve_chunk_prosody(tts_cfg, {"prosody": "buildup_fast"})
        inst_twist, sp_twist, gap_twist = NT.resolve_chunk_prosody(tts_cfg, {"prosody": "twist_drop"})
        _, sp_q, gap_q = NT.resolve_chunk_prosody(tts_cfg, {"prosody": "question_lift"})
        self.assertGreater(sp_fast, sp_twist)
        self.assertNotEqual(inst_fast, inst_twist)
        self.assertGreaterEqual(gap_q, 0.65)
        self.assertLessEqual(gap_fast, 0.20)

        # 2. Verify visual_beats gate blocks PPT tables / fake waveforms / leaked snake_case vars
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "vb_bad"
            studio.cmd_init(proj, "A", "vb_bad", "为什么视频3秒被划走", narrative="vox_evidence")
            ep = studio.load_episode(proj)
            ep["tts"]["chunks"] = [
                {"id": "01", "prosody": "hook_punch", "text": "你刷视频肯定遇过这种片子，画质很精致，可三秒就想划走。"},
                {"id": "02", "prosody": "question_lift", "text": "你以为是画面不够炫吗？"},
                {"id": "03", "prosody": "twist_drop", "text": "真正劝退你的不是画质，而是像念说明书一样没节奏。"},
                {"id": "04", "prosody": "payoff_settle", "text": "下次再想划走，先听它是不是在匀速念说明书。"},
            ]
            ep["visual_beats"] = [
                {
                    "cue_anchor": "画质很精致",
                    "hero_subject": "PPT表格展示 listicle_per_min 指标",
                    "visual_verb": "底部挂装饰波形",
                    "info_gain": "列出5行自查清单表",
                }
            ]
            studio.write_json(proj / "episode.json", ep)
            advisory = studio.cmd_story_check(proj)
            self.assertTrue(advisory["ok"], advisory)
            self.assertIn("listicle_per_min", str(advisory["warnings"]))
            ep["narrative"]["strict"] = True
            studio.write_json(proj / "episode.json", ep)
            sc = studio.cmd_story_check(proj)
            self.assertFalse(sc["ok"])
            err_blob = " | ".join(sc["errors"])
            self.assertIn("Hollow visual anti-pattern", err_blob)
            self.assertIn("listicle_per_min", err_blob)

            # 3. Clean single-hero concrete visual beats pass cleanly
            ep["visual_beats"] = [
                {
                    "cue_anchor": "三秒就想划走",
                    "hero_subject": "全屏手机播放真实视频界面",
                    "visual_verb": "大拇指在第2.8秒果断上滑将画面甩出屏外",
                    "info_gain": "直观呈现观众划走瞬间的手指动作与留存断崖",
                }
            ]
            studio.write_json(proj / "episode.json", ep)
            sc_ok = studio.cmd_story_check(proj)
            self.assertTrue(sc_ok["ok"], f"Expected clean visual_beats to pass, got: {sc_ok['errors']}")
            self.assertTrue(sc_ok["narrative_metrics"]["has_speed_variation"])
            self.assertTrue(sc_ok["narrative_metrics"]["has_dramatic_pause"])

    def test_adaptive_design_genesis_gate_and_brief(self):
        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "016-adaptive"
            res = studio.cmd_init(proj, "A", "016_adaptive", "自适应视觉系统测试", design="adaptive")
            self.assertEqual(res["design_mode"], "adaptive")
            ep = studio.load_episode(proj)
            self.assertEqual(ep["design_system"]["mode"], "adaptive")

            # An empty design worksheet is valid. Bad data types still fail.
            self.assertTrue(studio.cmd_design(proj)["ok"])
            ep["design_system"]["palette"]["semantic_colors"] = ["red"]
            studio.write_json(proj / "episode.json", ep)
            d_bad = studio.cmd_design(proj)
            self.assertFalse(d_bad["ok"])
            self.assertTrue(any("palette" in e for e in d_bad["errors"]))

            # Aesthetic checks are advisory unless the owner requests strict comparisons.
            ep["design_system"]["world_metaphor"] = "精密暗室审批终端"
            ep["design_system"]["palette"] = {
                "bg": "#06080D",
                "surface": "#0F141E",
                "ink": "#F8FAFC",
                "muted": "#94A3B8",
                "semantic_colors": {"a": "#111", "b": "#222", "c": "#333", "d": "#444"},
            }
            ep["design_system"]["story_primitives"] = [
                {"beat_id": "b1", "entity": "大字报卡片", "physical_action": "放装饰波形", "audio_cue": "click"},
                {"beat_id": "b2", "entity": "节点", "physical_action": "展开分支", "audio_cue": "ping"},
                {"beat_id": "b3", "entity": "光幕", "physical_action": "横扫筛查", "audio_cue": "drop"},
            ]
            studio.write_json(proj / "episode.json", ep)
            self.assertEqual(studio.cmd_design(proj)["warnings"], [])
            ep["design_system"]["invariants"]["flex_aesthetics"] = True
            studio.write_json(proj / "episode.json", ep)
            advisory = studio.cmd_design(proj, brief=True)
            self.assertTrue(advisory["ok"], advisory)
            self.assertIn("超过参考值 3", str(advisory["warnings"]))
            self.assertIn("反模式", str(advisory["warnings"]))
            self.assertNotIn("美学死底线", advisory["brief"])
            ep["design_system"]["invariants"]["flex_aesthetics"] = False
            studio.write_json(proj / "episode.json", ep)
            d_over = studio.cmd_design(proj)
            self.assertFalse(d_over["ok"])
            blob = " | ".join(d_over["errors"])
            self.assertIn("超过参考值 3", blob)
            self.assertIn("反模式", blob)

            # Clean story-native design system passes & renders director brief
            ep["design_system"]["palette"]["semantic_colors"] = {
                "analyze": "#38BDF8",
                "risk": "#F43F5E",
                "verified": "#10B981",
            }
            ep["design_system"]["story_primitives"][0] = {
                "beat_id": "b1",
                "entity": "审批终端与鼠标光标",
                "physical_action": "光标在按钮前1mm触发时间定格冲击波",
                "audio_cue": "0.5s silence + heartbeat",
            }
            ep["design_system"]["audio_arc"] = {
                "mood_progression": "克制悬停 → 风险拉升 → 机械锁止 → 温暖落地",
                "silence_beats": [{"t": 3.8, "dur_s": 0.5, "reason": "按钮前定格"}],
                "foley_cues": [{"t": 12.0, "sound": "beat_drop_lock"}],
            }
            studio.write_json(proj / "episode.json", ep)
            d_ok = studio.cmd_design(proj, brief=True)
            self.assertTrue(d_ok["ok"], f"Expected clean adaptive design to pass, got: {d_ok['errors']}")
            self.assertEqual(len(d_ok["warnings"]), 0)
            self.assertIn("精密暗室审批终端", d_ok["brief"])

    def test_b_line_promote_adaptive_and_brief(self):
        with tempfile.TemporaryDirectory() as td:
            run_dir = pathlib.Path(td) / "vibe-run"
            synthetic_review(
                run_dir,
                {"id": "b002_paper_bird", "title": "折翼纸鸟与微风",
                 "theme": "放手反而能飞得更远", "metaphor": "折纸飞鸟"},
                [
                    {"shot_id": "s1", "start_s": 0.0, "end_s": 3.0, "subject": "折纸飞鸟", "action": "在掌心微微颤动试图起飞", "audio_cue": "paper_rustle"},
                    {"shot_id": "s2", "start_s": 3.0, "end_s": 6.0, "subject": "透明玻璃罩", "action": "罩落压低气流导致翅膀折损", "audio_cue": "0.4s silence + low_boom"},
                    {"shot_id": "s3", "start_s": 6.0, "end_s": 8.0, "subject": "掌心松开后的纸鸟", "action": "乘上升气流穿出暗室飞向亮光", "audio_cue": "warm_chord_lift"},
                ],
                revision=2,
            )
            proj = pathlib.Path(td) / "b002-paper-bird"
            res = studio.cmd_promote(proj, run_dir, design="adaptive")
            self.assertEqual(res["design_mode"], "adaptive")
            ep = studio.load_episode(proj)
            ds = ep["design_system"]
            self.assertEqual(ds["mode"], "adaptive")
            self.assertEqual(ds["line"], "B")
            self.assertEqual(ds["invariants"]["vertical_safe_zone"], {"right_pct": 15, "bottom_pct": 20})
            self.assertEqual(len(ds["story_primitives"]), 3)
            self.assertEqual(ds["story_primitives"][0]["beat_id"], "s1")

            # Complete world/palette and verify B-line brief includes 9:16 safe-zone rule
            ds["world_metaphor"] = "微光暗室与半透明折纸风洞"
            ds["palette"] = {
                "bg": "#0A0C12",
                "surface": "#151924",
                "ink": "#F8FAFC",
                "muted": "#94A3B8",
                "semantic_colors": {"warmth": "#F59E0B", "pressure": "#64748B"},
            }
            ds["audio_arc"] = {
                "mood_progression": "轻盈试探 → 窒息停顿 → 释放舒展",
                "silence_beats": [{"t": 5.5, "dur_s": 0.45, "reason": "松手前抽空"}],
                "foley_cues": [{"t": 6.0, "sound": "paper_wing_lift"}],
            }
            studio.write_json(proj / "episode.json", ep)
            d_ok = studio.cmd_design(proj, brief=True)
            self.assertTrue(d_ok["ok"], f"Expected B-line adaptive design to pass, got: {d_ok['errors']}")
            self.assertIn("竖屏安全区（B 线抖音 9:16）", d_ok["brief"])
            self.assertIn("右侧 15% 与底部 20%", d_ok["brief"])

    def test_b_line_cross_genre_archetype_routing(self):
        import design_genesis as DG

        self.assertEqual(DG.recommend_b_archetype("弹球撞击木块演奏摇滚鼓点节奏"), "physics_rhythm")
        self.assertEqual(DG.recommend_b_archetype("500组混沌双摆蝴蝶效应与生命游戏涌现"), "emergence_chaos")
        self.assertEqual(DG.recommend_b_archetype("排序算法与囚徒困境博弈论声画可视化"), "algo_visual")
        self.assertEqual(DG.recommend_b_archetype("Three.js Shader 粒子光影动态排版概念片"), "shader_kinetic")
        self.assertEqual(DG.recommend_b_archetype("控制欲与放手：两只钟摆的情感隐喻"), "emotion_metaphor")

        with tempfile.TemporaryDirectory() as td:
            proj = pathlib.Path(td) / "b003-ball-rhythm"
            studio.cmd_init(proj, "B", "b003_ball_rhythm", "弹球撞击演奏多节拍鼓点", design="adaptive")
            ep = studio.load_episode(proj)
            self.assertNotIn("vibe_archetype", ep["design_system"])
            self.assertNotIn("vibe_paradigm", ep["design_system"])
            ds = ep["design_system"] = DG.build_adaptive_scaffold(
                ep["title"], line="B", vibe_archetype="physics_rhythm"
            )
            self.assertEqual(ds["vibe_archetype"], "physics_rhythm")
            self.assertEqual(ds["vibe_paradigm"], "one_shot_sim")
            self.assertGreaterEqual(ds["invariants"]["min_whitespace_ratio"], 0.70)
            brief = DG.format_director_brief(ep)
            self.assertIn("physics_rhythm", brief)
            self.assertIn("one_shot_sim", brief)

    def test_g15_story_wrapped_numbers_and_clause_cadence(self):
        import narrative_templates as NT

        # 3 consecutive bare numeric chunks + 100% staccato clauses -> triggers G15 advisory warnings
        chunks_bare = [
            {"id": "1", "prosody": "hook_punch", "text": "你算过这笔费用总账吗，整体直接亏掉九成。"},
            {"id": "2", "prosody": "buildup_fast", "text": "年度折旧12000，固定利息3800。"},
            {"id": "3", "prosody": "buildup_fast", "text": "常规保养4500，商业保险6200。"},
            {"id": "4", "prosody": "twist_drop", "text": "但期末残值21000，附加税率13%。"},
            {"id": "5", "prosody": "evidence_crisp", "text": "月度均值950，历史中位420。"},
            {"id": "6", "prosody": "question_lift", "text": "计息分母365，折算系数0.72？"},
            {"id": "7", "prosody": "contrast_roast", "text": "反过来重算，净差额16800。"},
            {"id": "8", "prosody": "buildup_fast", "text": "月度摊销1400，额外损耗880。"},
            {"id": "9", "prosody": "payoff_settle", "text": "这笔费用总账算清楚，直接省下九成。"},
        ]
        rep_bare = NT.audit_narrative(chunks_bare, line="A")
        w_blob = " | ".join(rep_bare["warnings"])
        self.assertGreaterEqual(rep_bare["metrics"]["max_bare_number_streak"], 3)
        self.assertIn("Bare-number overload", w_blob)
        self.assertIn("Over-fragmented staccato clauses", w_blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
