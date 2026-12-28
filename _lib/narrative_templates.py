#!/usr/bin/env python3
"""Cross-Domain Narrative Templates & Structural Story-Check Gate (_lib/narrative_templates.py).

Distilled from:
- Bilibili 55-creator / 278 paired high-density talking-head transcripts (146 high vs 132 low)
- 8 cross-domain top benchmarks (小Lin说, 半佛仙人, Vox, 回形针, 3Blue1Brown, Veritasium, Fireship, 影视飓风)

Provides:
- 4 battle-tested 60-90s A-line narrative templates (all built on structure=A problem->twist->proof->loop)
- 10 concrete Remotion editing grammar rules (G1-G10)
- `recommend_template()` router & `audit_narrative()` Gate 1 structural checker
"""
from __future__ import annotations

import re
from typing import Any


EDITING_GRAMMAR: dict[str, dict[str, str]] = {
    "G1_first_cut_hook": {
        "code": "G1",
        "name": "黄金 1.5s 首切",
        "target": "first_cut_t <= 2.0s",
        "rule": "0-1.5s 内完成强视觉状态切换（报错/账单数字硬切到主角现场），严禁挂静态标题卡超过 1.5s。",
    },
    "G2_evidence_zoom": {
        "code": "G2",
        "name": "证据先行 + 红框推镜",
        "target": "evidence_sync = true",
        "rule": "提到数字/报错/日志/价格时先铺真实截图或录屏，0.2s 后推镜 scale(1->1.45) 并绘制高亮红/绿框。",
    },
    "G3_focus_cadence": {
        "code": "G3",
        "name": "每 5-8s 视觉焦点切换",
        "target": "cuts_per_min >= 8, v_max_static_run <= 8.0s",
        "rule": "单镜头内部每 4-7s 必须有显著状态变化（子切镜/推拉/翻面/数据重排），消灭 10s 静滞卡片。",
    },
    "G4_media_diversity": {
        "code": "G4",
        "name": "景别与媒介混切",
        "target": "v_scene_diversity >= 0.45",
        "rule": "60s 内混切至少 3 种视觉媒介（真实录屏/截图 + 动态信息图 + 大字报/终端流），相邻两拍布局不重复。",
    },
    "G5_beat_drop_pause": {
        "code": "G5",
        "name": "反转前 0.45s 气口 + BGM 抽空",
        "target": "gap_before_pivot >= 0.35s",
        "rule": "关键认知反转句前强制留 0.35-0.50s 气口并抽空 BGM，配低频 whoosh/thud 进新镜头。",
    },
    "G6_ledger_counter": {
        "code": "G6",
        "name": "数字滚轮 + 红绿盈亏条",
        "target": "dynamic_numbers = true",
        "rule": "金额/耗时/倍数用 0.6s 滚轮动画定格，配合红（代价）->绿（收益）进度条直观拉开反差。",
    },
    "G7_word_locked_highlight": {
        "code": "G7",
        "name": "逐字对齐微锚点高亮",
        "target": "sync_err <= 3 frames",
        "rule": "利用 timeline.json 逐字时间戳，念到核心动词/数字时 ±3 帧内触发划线、脉冲或红叉/绿勾盖章。",
    },
    "G8_anti_static_floor": {
        "code": "G8",
        "name": "持续微动底层",
        "target": "v_static_ratio <= 0.40",
        "rule": "解释段落叠加 Ken Burns 微推 (1.00->1.05)、流动光点或终端光标，彻底消灭像素冻屏。",
    },
    "G9_visual_payoff_loop": {
        "code": "G9",
        "name": "同构图 Before/After 闭环",
        "target": "payoff_loop = true",
        "rule": "结尾复用开头同一视觉隐喻/截图构图，以滑块擦除或绿灯覆盖完成问题解决的视觉呼应。",
    },
    "G10_silent_cta_pill": {
        "code": "G10",
        "name": "静默角标承接引流",
        "target": "end_cta_sec <= 4.0s (<= 7%)",
        "rule": "取消口播长段引流，仅在末 3-4s 右下角弹出静默角标提示置顶评论清单。",
    },
    "G11_micro_prosody_wave": {
        "code": "G11",
        "name": "微拍语速波浪 + 戏剧大呼吸",
        "target": "chunks >= 10, rate_cv >= 0.18, pause_long_min >= 2.0",
        "rule": "60s 口播拆为 10-16 个微拍（每拍 10-25 字），按角色映射差异化 speed(0.88-1.08)/instruct，核心反转与反问前留 0.65-0.95s 大呼吸停顿。",
    },
    "G12_show_dont_echo": {
        "code": "G12",
        "name": "逐拍一主角 + 禁抄台词与 PPT 表格",
        "target": "visual_beats >= 10, zero_hollow_shells = true",
        "rule": "每 3-5s 绑定 1 个 visual_beat（单视觉主角 + 具象视觉动词 + 字幕外新信息增量）；严禁抄台词大字报、PPT 汇总表格、邮票拼贴、装饰性假 UI 壳子与英文代码变量名。",
    },
    "G13_primary_source_rigor": {
        "code": "G13",
        "name": "一手信源卡片 + 诚实边界角标",
        "target": "evidence_sources >= 2, provenance_badges = true",
        "rule": "核心数字/法条/实验结论必须配拟物纸质文献卡逐词荧光笔高亮或官方出处注记；AI 生成示意图必打 `AI 示意` 角标，实拍必打 `资料画面：…`，估算口径右上角必打说明注记。",
    },
    "G14_clean_micro_subtitles": {
        "code": "G14",
        "name": "4-12 字无标点微短句呼吸字幕",
        "target": "cue_chars <= 14, zero_pill_clutter = true, chapter_pause >= 1.0s",
        "rule": "调查纪实模式下字幕拆为 4-12 字（上限 14 字）无标点纯白微短句，取消笨重胶囊黑框；章节切换处留 1.0-1.6s 戏剧空白。",
    },
    "G15_story_wrapped_numbers": {
        "code": "G15",
        "name": "数据故事包裹 + 长短句交替暴击",
        "target": "bare_num_streak < 3, short_punch_ratio in [0.20, 0.72]",
        "rule": "硬数字前后必须紧挨具体人物/场景/动作包裹，禁止连续 3 拍堆裸数字报账；中长铺垫句与 <=10 字短句交替，核弹短句前留 >=0.32s 蓄力停顿。",
    },
}

# Distilled from 12 cross-domain top creators (毕导/小Lin/差评/影视飓风/回形针/大象/半佛/Vox/Kurzgesagt/Veritasium/3B1B/Fireship)
PROSODY_PROFILES: dict[str, dict[str, Any]] = {
    "hook_punch": {
        "speed": 0.95,
        "gap_after": 0.35,
        "instruct": "You are a helpful assistant. 语气笃定、带强烈好奇心钩子与现场感的口播，咬字清晰有分量，不要赶语速<|endofprompt|>",
    },
    "question_lift": {
        "speed": 0.92,
        "gap_after": 0.72,
        "instruct": "You are a helpful assistant. 带自然反问与质疑感的口播，句尾微微上扬留出悬念感，语速略放慢<|endofprompt|>",
    },
    "buildup_fast": {
        "speed": 1.06,
        "gap_after": 0.14,
        "instruct": "You are a helpful assistant. 轻快紧凑、连贯推进的叙述口播，节奏明快利落<|endofprompt|>",
    },
    "twist_drop": {
        "speed": 0.88,
        "gap_after": 0.48,
        "instruct": "You are a helpful assistant. 沉稳加重、放慢语速砸出核心反转的口播，重点词咬字有力，带一针见血的揭示感<|endofprompt|>",
    },
    "evidence_crisp": {
        "speed": 0.96,
        "gap_after": 0.42,
        "instruct": "You are a helpful assistant. 干脆利落、客观有说服力的科技取证口播，关键数字与对比词清晰重读<|endofprompt|>",
    },
    "contrast_roast": {
        "speed": 1.04,
        "gap_after": 0.35,
        "instruct": "You are a helpful assistant. 带一点轻松吐槽与打脸反差感的口播，语气鲜活自然，拒绝播音腔<|endofprompt|>",
    },
    "payoff_settle": {
        "speed": 0.90,
        "gap_after": 0.50,
        "instruct": "You are a helpful assistant. 从容沉稳、带余味收束的总结口播，语速放缓，最后一句话落地有力量<|endofprompt|>",
    },
    "doc_calm_narration": {
        "speed": 0.94,
        "gap_after": 0.32,
        "instruct": "You are a helpful assistant. 低沉磁性、克制沉稳的调查纪录片男中音叙述，呼吸自然从容，绝不播音腔或赶语速<|endofprompt|>",
    },
    "chapter_silence_pivot": {
        "speed": 0.89,
        "gap_after": 1.25,
        "instruct": "You are a helpful assistant. 深沉有力、一字一顿抛出核心悬念或章节标题的纪录片口播，句尾干净收住留出大片呼吸空白<|endofprompt|>",
    },
}


def resolve_chunk_prosody(tts_cfg: dict[str, Any], chunk: dict[str, Any]) -> tuple[str, float, float]:
    """Resolve (instruct, speed, gap_after) for a chunk, honoring optional `prosody` profile."""
    prof = PROSODY_PROFILES.get(str(chunk.get("prosody") or "").strip(), {})
    instruct = str(chunk.get("instruct") or prof.get("instruct") or tts_cfg.get("instruct", ""))
    speed = float(chunk.get("speed") if chunk.get("speed") is not None else prof.get("speed", tts_cfg.get("speed", 1.0)))
    gap_after = float(chunk.get("gap_after") if chunk.get("gap_after") is not None else prof.get("gap_after", 0.35))
    return instruct, speed, gap_after

DEFAULT_EDITING_TARGETS: dict[str, float] = {
    "first_cut_t_max": 2.0,
    "v_max_static_run_max": 8.0,
    "v_scene_diversity_min": 0.45,
    "v_static_ratio_max": 0.40,
    "cuts_per_min_min": 8.0,
}


NARRATIVE_TEMPLATES: dict[str, dict[str, Any]] = {
    "ledger_reversal": {
        "id": "ledger_reversal",
        "name": "财经账本反转式",
        "benchmark": "小Lin说 / 半佛仙人 / PolyMatter",
        "summary": "用钱账/时间账反差开场 -> 常规方案算账打脸 -> 气口反转拆解破局机制 -> 真机实证 -> 同账本闭环。",
        "recommended_styles": ["daylight_bento", "editorial_neopop"],
        "target_dur_s": [55, 75],
        "target_rate_cps": 4.4,
        "keywords": ["成本", "省钱", "算力", "显卡", "双机", "电费", "订阅", "月租", "赚钱", "副业", "时间", "效率", "部署"],
        "editing_targets": DEFAULT_EDITING_TARGETS,
        "beats": [
            {
                "id": "B1",
                "role": "hook_stakes",
                "label": "账本冲击（结果反差前置）",
                "time_window_s": [0, 8],
                "target_chars": [28, 42],
                "requires_pause_before": False,
                "grammar": ["G1_first_cut_hook", "G6_ledger_counter"],
                "requirement": "抛出具体生活场景 + 钱/时间账反差，观众视角代入，禁止提前抛架构/工具黑话。",
            },
            {
                "id": "B2",
                "role": "naive_trap",
                "label": "常规解法翻车",
                "time_window_s": [8, 20],
                "target_chars": [45, 60],
                "requires_pause_before": False,
                "grammar": ["G3_focus_cadence", "G6_ledger_counter"],
                "requirement": "顺着观众第一直觉说出常规方案，并用真实高价/失联代价当场打脸。",
            },
            {
                "id": "B3",
                "role": "pivot_insight",
                "label": "认知转折（大白话拆账）",
                "time_window_s": [20, 35],
                "target_chars": [50, 70],
                "requires_pause_before": True,
                "grammar": ["G5_beat_drop_pause", "G4_media_diversity"],
                "requirement": "转折 #1：0.45s 气口抽空 BGM 后，用一句生活类比讲透破局原理，严禁 1-2-3 清单。",
            },
            {
                "id": "B4",
                "role": "proof_climax",
                "label": "实证高潮（真机日志/产出）",
                "time_window_s": [35, 55],
                "target_chars": [65, 90],
                "requires_pause_before": True,
                "grammar": ["G2_evidence_zoom", "G7_word_locked_highlight", "G8_anti_static_floor"],
                "requirement": "转折 #2：切入真实录屏/日志与具体时间点，红框圈注实测耗时与零额外成本。",
            },
            {
                "id": "B5",
                "role": "payoff_loop",
                "label": "同账本回扣闭环",
                "time_window_s": [55, 68],
                "target_chars": [32, 50],
                "requires_pause_before": False,
                "grammar": ["G9_visual_payoff_loop", "G10_silent_cta_pill"],
                "requirement": "回扣 B1 同一笔账留下认知余味；零口播长段硬广，引流交由右下角静默角标。",
            },
        ],
    },
    "vox_evidence": {
        "id": "vox_evidence",
        "name": "Vox 证据链探案式",
        "benchmark": "Vox / Johnny Harris / 回形针",
        "summary": "异常证据先行 -> 推翻直觉假设 -> 顺藤摸瓜揭示单一根因 -> 实测修复证据 -> 同构图闭环。",
        "recommended_styles": ["infinite_whiteboard", "editorial_neopop"],
        "target_dur_s": [60, 80],
        "target_rate_cps": 4.3,
        "keywords": ["翻车", "复盘", "自动化", "管线", "风控", "防封", "限流", "门禁", "视频", "剪辑", "台词", "工作流"],
        "editing_targets": DEFAULT_EDITING_TARGETS,
        "beats": [
            {
                "id": "B1",
                "role": "hook_evidence",
                "label": "异常证据先行（Open Loop）",
                "time_window_s": [0, 9],
                "target_chars": [30, 42],
                "requires_pause_before": False,
                "grammar": ["G1_first_cut_hook", "G2_evidence_zoom"],
                "requirement": "锁定单一核心矛盾，先亮出具体翻车/异常现场，5 秒内连结到观众自身痛点。",
            },
            {
                "id": "B2",
                "role": "false_lead",
                "label": "直觉假设破产",
                "time_window_s": [9, 22],
                "target_chars": [45, 62],
                "requires_pause_before": False,
                "grammar": ["G3_focus_cadence", "G7_word_locked_highlight"],
                "requirement": "说出观众以为的表象原因，紧接着用真实证据打红叉推翻它，保持严密因果链。",
            },
            {
                "id": "B3",
                "role": "pivot_root_cause",
                "label": "顺藤摸瓜揭示根因",
                "time_window_s": [22, 38],
                "target_chars": [55, 72],
                "requires_pause_before": True,
                "grammar": ["G5_beat_drop_pause", "G4_media_diversity"],
                "requirement": "转折 #1：0.45s 气口后揭示被忽略的底层机制（如锁死时间轴 vs 锁死绑定关系）。",
            },
            {
                "id": "B4",
                "role": "proof_demo",
                "label": "单点改动实证",
                "time_window_s": [38, 58],
                "target_chars": [70, 95],
                "requires_pause_before": True,
                "grammar": ["G2_evidence_zoom", "G8_anti_static_floor"],
                "requirement": "转折 #2：真实展示一次具体改动如何触发局部重算与红绿灯拦停，拒绝 Changelog 报菜名。",
            },
            {
                "id": "B5",
                "role": "payoff_loop",
                "label": "悬念回扣 + 可迁移准则",
                "time_window_s": [58, 72],
                "target_chars": [35, 50],
                "requires_pause_before": False,
                "grammar": ["G9_visual_payoff_loop", "G10_silent_cta_pill"],
                "requirement": "回到 B1 的异常现场展示被彻底消灭的结果，给出一句可迁移判断准则。",
            },
        ],
    },
    "fireship_contrast": {
        "id": "fireship_contrast",
        "name": "Fireship 高密吐槽对比式",
        "benchmark": "Fireship / 影视飓风",
        "summary": "0 秒共鸣吐槽 -> 极简原理一图懂 -> 真实压测踩坑 -> 极限反杀对比 -> 适合/别碰干脆定论。",
        "recommended_styles": ["noir_terminal", "iso_3d_factory"],
        "target_dur_s": [55, 70],
        "target_rate_cps": 4.5,
        "keywords": ["对比", "横评", "本地", "开源", "脚本", "命令行", "终端", "提效", "替代", "工具", "模型", "配音"],
        "editing_targets": {
            **DEFAULT_EDITING_TARGETS,
            "v_static_ratio_max": 0.48,
            "v_scene_diversity_min": 0.48,
        },
        "beats": [
            {
                "id": "B1",
                "role": "hook_roast",
                "label": "0 秒精准吐槽入戏",
                "time_window_s": [0, 7],
                "target_chars": [25, 38],
                "requires_pause_before": False,
                "grammar": ["G1_first_cut_hook", "G4_media_diversity"],
                "requirement": "一句话戳中具象崩溃瞬间，零寒暄零自夸，1.5s 内快切 2-3 个现场画面。",
            },
            {
                "id": "B2",
                "role": "core_mechanic",
                "label": "极简原理一图懂",
                "time_window_s": [7, 19],
                "target_chars": [45, 58],
                "requires_pause_before": False,
                "grammar": ["G3_focus_cadence", "G7_word_locked_highlight"],
                "requirement": "用 1 个生活类比讲清核心优势，每 3-4s 切换一个视觉状态。",
            },
            {
                "id": "B3",
                "role": "stress_pivot",
                "label": "真实压测踩坑反转",
                "time_window_s": [19, 34],
                "target_chars": [50, 68],
                "requires_pause_before": True,
                "grammar": ["G5_beat_drop_pause", "G2_evidence_zoom"],
                "requirement": "转折 #1：0.4s 气口 + 重击，诚实展示实测爆显存/限速等真实大坑，建立极强可信度。",
            },
            {
                "id": "B4",
                "role": "comeback_proof",
                "label": "极限反杀分屏实测",
                "time_window_s": [34, 52],
                "target_chars": [65, 85],
                "requires_pause_before": True,
                "grammar": ["G2_evidence_zoom", "G6_ledger_counter"],
                "requirement": "转折 #2：展示单点改动反杀后的分屏跑秒与硬数据对比。",
            },
            {
                "id": "B5",
                "role": "verdict_loop",
                "label": "适合用 / 别折腾干脆定论",
                "time_window_s": [52, 64],
                "target_chars": [32, 48],
                "requires_pause_before": False,
                "grammar": ["G9_visual_payoff_loop", "G10_silent_cta_pill"],
                "requirement": "明确给出谁该用、谁别碰的决策边界，一句话呼应开头痛点。",
            },
        ],
    },
    "veritasium_paradox": {
        "id": "veritasium_paradox",
        "name": "Veritasium 反直觉揭秘式",
        "benchmark": "Veritasium / 3Blue1Brown / 毕导",
        "summary": "直觉陷阱先行 -> 顺着直觉推演 -> 实验当场打脸 -> 微观底层揭秘 -> 认知升级回扣。",
        "recommended_styles": ["iso_3d_factory", "infinite_whiteboard"],
        "target_dur_s": [60, 85],
        "target_rate_cps": 4.2,
        "keywords": ["为什么", "真相", "反直觉", "原理", "幻觉", "算法", "底层", "实验", "以为", "其实", "机制", "揭秘"],
        "editing_targets": DEFAULT_EDITING_TARGETS,
        "beats": [
            {
                "id": "B1",
                "role": "hook_paradox",
                "label": "直觉陷阱 / 奇观先行",
                "time_window_s": [0, 9],
                "target_chars": [30, 42],
                "requires_pause_before": False,
                "grammar": ["G1_first_cut_hook", "G8_anti_static_floor"],
                "requirement": "抛出一个 90% 人会答错的具体选择或反直觉视觉奇观，勾起验证欲。",
            },
            {
                "id": "B2",
                "role": "intuition_trap",
                "label": "顺着直觉推演",
                "time_window_s": [9, 22],
                "target_chars": [45, 62],
                "requires_pause_before": False,
                "grammar": ["G3_focus_cadence", "G8_anti_static_floor"],
                "requirement": "帮观众把看似合理的直觉说出来，建立“理所当然”的预期。",
            },
            {
                "id": "B3",
                "role": "pivot_shatter",
                "label": "实验当场打脸",
                "time_window_s": [22, 38],
                "target_chars": [55, 72],
                "requires_pause_before": True,
                "grammar": ["G5_beat_drop_pause", "G4_media_diversity"],
                "requirement": "转折 #1：0.45s 气口抽空 BGM，实测结果与直觉完全相反，立刻引出“为什么”。",
            },
            {
                "id": "B4",
                "role": "mechanism_reveal",
                "label": "微观机制逐层剥开",
                "time_window_s": [38, 60],
                "target_chars": [70, 95],
                "requires_pause_before": True,
                "grammar": ["G2_evidence_zoom", "G7_word_locked_highlight"],
                "requirement": "转折 #2：从宏观 Zoom-in 进入微观机制演示，每 6-8s 切换视角。",
            },
            {
                "id": "B5",
                "role": "payoff_loop",
                "label": "认知升级回扣陷阱",
                "time_window_s": [60, 75],
                "target_chars": [35, 52],
                "requires_pause_before": False,
                "grammar": ["G9_visual_payoff_loop", "G10_silent_cta_pill"],
                "requirement": "回放 B1 陷阱并叠加底层透视层，让观众获得恍然大悟的爽感。",
            },
        ],
    },
    "investigative_ledger": {
        "id": "investigative_ledger",
        "name": "调查账本纪实式（陈总 Remotion 标杆母版）",
        "benchmark": "cxy_5238 (分众电梯百亿账本) / Vox / 一只好奇喵 / 十月Archive",
        "summary": "具身日常痛点切入 -> 微观成本 vs 宏观百亿量级反差 -> 年报/法条双一手信源荧光笔对撞 -> 切身利益追问 -> 延迟片名卡+1.25s大留白进入正片溯源。",
        "recommended_styles": ["noir_terminal", "editorial_neopop"],
        "target_dur_s": [75, 180],
        "target_rate_cps": 3.9,
        "keywords": ["账本", "百亿", "生意", "商业", "财报", "年报", "民法典", "法律", "业主", "真相", "内幕", "调查", "行业", "暴利"],
        "editing_targets": {
            "first_cut_t_max": 48.0,
            "v_max_static_run_max": 8.0,
            "v_scene_diversity_min": 0.22,
            "v_static_ratio_max": 0.68,
            "cuts_per_min_min": 2.0,
        },
        "beats": [
            {
                "id": "B1",
                "role": "embodied_cold_open",
                "label": "具身日常切肤场景（0概念黑话）",
                "time_window_s": [0, 14],
                "target_chars": [40, 58],
                "requires_pause_before": False,
                "grammar": ["G8_anti_static_floor", "G14_clean_micro_subtitles"],
                "requirement": "第二人称『你』切入高频生活痛点（如进电梯手机信号掉一格、广告连喊三遍），配写实场景取景框。",
            },
            {
                "id": "B2",
                "role": "micro_macro_scale",
                "label": "微观成本 vs 宏观百亿量级反差",
                "time_window_s": [14, 28],
                "target_chars": [45, 65],
                "requires_pause_before": False,
                "grammar": ["G6_ledger_counter", "G13_primary_source_rigor"],
                "requirement": "先算单点极低微观成本（如电费不到180块+右上角估算口径注记），再拉出全国连网百亿级宏观体量（跨>=6个数量级）。",
            },
            {
                "id": "B3",
                "role": "dual_primary_evidence",
                "label": "财报/法条双一手信源铁证对撞",
                "time_window_s": [28, 52],
                "target_chars": [75, 105],
                "requires_pause_before": True,
                "grammar": ["G7_word_locked_highlight", "G13_primary_source_rigor"],
                "requirement": "亮出拟物纸质年报/法条/论文卡片，随口播逐词触发琥珀黄荧光笔高亮核心结论（如『属于业主共有』）。",
            },
            {
                "id": "B4",
                "role": "stake_interrogation_title",
                "label": "切身利益灵魂拷问 + 延迟片名大留白",
                "time_window_s": [52, 65],
                "target_chars": [35, 55],
                "requires_pause_before": True,
                "grammar": ["G5_beat_drop_pause", "G14_clean_micro_subtitles"],
                "requirement": "直戳观众切身利益追问引爆评论区（『这笔钱你在公告栏见过吗』）-> 亮出期次片名卡 -> 强制留白 >=1.1s。",
            },
            {
                "id": "B5",
                "role": "origin_mechanism_payoff",
                "label": "历史溯源/底层机制揭晓与回扣",
                "time_window_s": [65, 150],
                "target_chars": [80, 320],
                "requires_pause_before": True,
                "grammar": ["G9_visual_payoff_loop", "G13_primary_source_rigor"],
                "requirement": "用GeoJSON地图/历史资料画面讲清商业或机制源头，最终回扣开场同一笔账。",
            },
        ],
    },
}


# ---------------------------------------------------------------------------
# Gate 1 Structural Narrative Audit (calibrated on Stage 2 + Top-8 benchmarks)
# ---------------------------------------------------------------------------

LISTICLE_PATTERNS = [
    re.compile(r"第[一二三四五六七八九十123456789]步"),
    re.compile(r"第[一二三四五六七八九十123456789][点条个种项]"),
    re.compile(r"(?:首先|其次|再次|最后一[步点个条项])"),
]

JARGON_TERMS = (
    "轻量云机", "加密隧道", "虚拟局域网", "密钥穿透", "零公网端口", "公网端口",
    "哈希缓存", "门禁", "管线", "流水线", "docker", "tailscale", "ssh",
    "remotion", "cosyvoice", "faster-whisper", "whisper", "webgl", "shader",
    "cuda", "json", "dsl", "mcp", "api", "llm", "rag", "agent", "webhook",
    "token", "gpu", "cpu", "cli", "venv", "ffmpeg", "lufs",
)

TURN_MARKERS = (
    "但是", "但其实", "但", "其实", "然而", "反过来", "结果反而", "没想到",
    "真正", "症结", "直到", "偏偏", "根本不是", "恰恰相反", "换句话说",
    "离谱的是", "救场的是", "卡死的", "打脸", "相反",
)

TEACHER_OPENERS = (
    "今天带大家", "大家好", "本期视频", "今天我们来聊聊", "今天给大家介绍", "欢迎来到",
)

CTA_MARKERS = (
    "放评论区", "找我交流", "想要同款", "欢迎交流", "评论区见", "点个关注",
    "一键三连", "点赞收藏", "私信我", "后台回复", "加我",
)

STOP_CHARS = set("的了是在我有你他她它们这那就也都和与及或但而如果因为所以把被让给向从到对用很更最个一二三四五六七八九十零吗呢吧啊呀哦嗯么，。！？、；：（）《》“”‘’—…· ")


def recommend_template(title: str, style_preset: str | None = None) -> dict[str, Any]:
    """Recommend the best narrative template for an episode title and optional visual style."""
    text = (title or "").lower()
    scored: list[tuple[float, str, dict[str, Any]]] = []
    for tid, tpl in NARRATIVE_TEMPLATES.items():
        kw_hits = [kw for kw in tpl["keywords"] if kw.lower() in text]
        score = float(len(kw_hits)) * 2.0
        if style_preset and style_preset in tpl["recommended_styles"]:
            score += 0.8
        scored.append((score, tid, {"id": tid, "name": tpl["name"], "score": round(score, 2), "matched_keywords": kw_hits}))

    scored.sort(key=lambda x: (-x[0], x[1]))
    # Default fallback if no keyword hits: vox_evidence for general A-line stories
    best_id = scored[0][1] if scored[0][0] > 0 else "vox_evidence"
    return {
        "recommended": best_id,
        "candidates": [item[2] for item in scored],
    }


def build_episode_narrative_block(template_id: str, routing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build the `narrative` section stored in `episode.json`."""
    if template_id not in NARRATIVE_TEMPLATES:
        raise ValueError(f"Unknown narrative template '{template_id}'. Valid: {list(NARRATIVE_TEMPLATES.keys())}")
    tpl = NARRATIVE_TEMPLATES[template_id]
    return {
        "template": tpl["id"],
        "name": tpl["name"],
        "benchmark": tpl["benchmark"],
        "target_dur_s": tpl["target_dur_s"],
        "target_rate_cps": tpl["target_rate_cps"],
        "editing_targets": tpl["editing_targets"],
        "beats": [
            {
                "id": b["id"],
                "role": b["role"],
                "label": b["label"],
                "time_window_s": b["time_window_s"],
                "requires_pause_before": b["requires_pause_before"],
                "grammar": b["grammar"],
            }
            for b in tpl["beats"]
        ],
        "routing": routing or {},
    }


def _count_spoken_chars(text: str) -> int:
    return sum(1 for c in text if "\u4e00" <= c <= "\u9fff" or c.isalnum())


def _extract_bigrams(text: str) -> set[str]:
    clean = "".join(c for c in text.lower() if ("\u4e00" <= c <= "\u9fff" or c.isalnum()) and c not in STOP_CHARS)
    if len(clean) < 2:
        return set(clean)
    return {clean[i : i + 2] for i in range(len(clean) - 1)}


def _extract_jargon_hits(text: str) -> list[str]:
    low = text.lower()
    hits: list[str] = []
    for term in JARGON_TERMS:
        t = term.lower()
        if t.isascii():
            if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", low):
                hits.append(term)
        else:
            if t in low:
                hits.append(term)
    return hits


def audit_narrative(
    chunks: list[dict[str, Any]],
    template_id: str | None = None,
    line: str = "A",
    tts_cfg: dict[str, Any] | None = None,
    visual_beats: list[dict[str, Any]] | None = None,
    *,
    strict: bool = False,
) -> dict[str, Any]:
    """Describe a draft. Only explicit strict mode blocks on the legacy writing heuristics."""
    errors: list[str] = []
    warnings: list[str] = []

    if not chunks:
        return {
            "template": template_id,
            "metrics": {"chunks": 0, "total_chars": 0, "est_duration_s": 0.0},
            "errors": [],
            "warnings": ["No TTS script chunks found yet."] if (tts_cfg or {}).get("enabled") else [],
        }

    tpl = NARRATIVE_TEMPLATES.get(template_id or "")
    rate_cps = float(tpl["target_rate_cps"]) if tpl else 4.4

    _tts_cfg = tts_cfg or {}
    texts = [str(ch.get("text", "")).strip() for ch in chunks]
    gaps = [resolve_chunk_prosody(_tts_cfg, ch)[2] for ch in chunks]
    char_counts = [_count_spoken_chars(t) for t in texts]
    total_chars = sum(char_counts)
    total_gaps = sum(gaps)
    est_dur_s = round(total_chars / rate_cps + total_gaps, 1)
    est_min = max(est_dur_s / 60.0, 0.25)

    full_text = "".join(texts)

    # First ~15s window (approx 66 spoken chars at 4.4 cps)
    first_15s_chars = ""
    acc_s = 0.0
    for t, c_cnt, g in zip(texts, char_counts, gaps):
        if acc_s >= 15.0 and first_15s_chars:
            break
        first_15s_chars += t
        acc_s += c_cnt / rate_cps + g
    first_15s_window = first_15s_chars[:72]

    # 1. Listicle markers
    listicle_hits: list[str] = []
    for pat in LISTICLE_PATTERNS:
        listicle_hits.extend(pat.findall(full_text))
    listicle_per_min = round(len(listicle_hits) / est_min, 2)

    # 2. First-15s jargon density
    jargon_hits_15s = _extract_jargon_hits(first_15s_window)
    jargon_15s = len(jargon_hits_15s)

    # 3. Audience perspective ratio in first 15s
    you_cnt = first_15s_window.count("你") + first_15s_window.count("咱") + first_15s_window.count("大家")
    me_cnt = first_15s_window.count("我")
    hook_you_ratio = round(you_cnt / max(you_cnt + me_cnt, 1), 3) if (you_cnt + me_cnt) > 0 else 0.0

    # 4. Opening conflict / teacher-opener check
    hook_text = texts[0]
    has_teacher_opener = any(op in hook_text for op in TEACHER_OPENERS)
    # 5. Cognitive turn count (semantic twist markers across full script)
    turn_hits = [m for m in TURN_MARKERS if m in full_text]
    # Count occurrences across chunks (at most 1 per chunk to avoid double-counting same sentence)
    turn_chunks = sum(1 for t in texts[1:] if any(m in t for m in TURN_MARKERS))
    turn_per_min = round(turn_chunks / est_min, 2)

    # 6. Breath pause before mid-script pivots
    mid_gaps = gaps[:-1] if len(gaps) > 1 else gaps
    max_mid_gap = round(max(mid_gaps), 2) if mid_gaps else 0.0

    # 7. Ending CTA bloat & payoff loop
    last_text = texts[-1]
    last_dur_s = round(char_counts[-1] / rate_cps + gaps[-1], 1)
    cta_hits_end = [m for m in CTA_MARKERS if m in last_text]
    end_cta_ratio = round(last_dur_s / max(est_dur_s, 1.0), 3) if cta_hits_end else 0.0

    hook_bg = _extract_bigrams(texts[0])
    end_bg = _extract_bigrams(last_text)
    payoff_overlap = round(len(hook_bg & end_bg) / max(len(hook_bg), 1), 3) if (len(chunks) >= 2 and hook_bg) else 0.0

    is_full_a_script = (line.upper() == "A") and (len(chunks) >= 3) and (est_dur_s >= 30.0)

    # Surface signals without prescribing a particular arc, duration, or voice.
    findings = errors if strict else warnings
    if has_teacher_opener:
        findings.append("Opening includes a host greeting.")
    if jargon_15s:
        target = findings if jargon_15s >= 2 and is_full_a_script else warnings
        target.append(f"First-15s jargon ({jargon_15s} terms): {', '.join(jargon_hits_15s[:5])}.")
    if is_full_a_script:
        if listicle_hits:
            target = findings if len(listicle_hits) >= 2 else warnings
            target.append(f"Listicle markers detected: {', '.join(listicle_hits[:4])}.")
        if turn_chunks == 0 and (strict or tpl):
            findings.append("Zero cognitive turns detected by keyword matching. A turn may be implicit or unnecessary.")
        if cta_hits_end:
            target = findings if end_cta_ratio > 0.12 else warnings
            target.append(f"Ending chunk with CTA accounts for {end_cta_ratio:.0%} of estimated duration.")
        if tpl:
            target_lo, target_hi = tpl["target_dur_s"]
            if not (target_lo - 10 <= est_dur_s <= target_hi + 10):
                warnings.append(f"Estimated duration {est_dur_s}s differs from selected template ({target_lo}-{target_hi}s).")

    # Check template beat coverage if chunks declare `role`
    beat_roles_declared = [ch.get("role") for ch in chunks if ch.get("role")]
    if tpl and beat_roles_declared:
        expected_roles = [b["role"] for b in tpl["beats"]]
        missing_roles = [r for r in expected_roles if r not in beat_roles_declared]
        if missing_roles:
            warnings.append(f"Template '{tpl['id']}' missing declared beat role(s): {', '.join(missing_roles)}.")

    # 8. Prosody measurements
    speeds_used = []
    prosodies_used = set()
    for ch in chunks:
        _, sp, _ = resolve_chunk_prosody(_tts_cfg, ch)
        speeds_used.append(round(sp, 3))
        if ch.get("prosody"):
            prosodies_used.add(str(ch["prosody"]))
    max_chunk_chars = max(char_counts) if char_counts else 0
    has_dramatic_pause = any(g >= 0.65 for g in mid_gaps)
    has_speed_variation = (len(set(speeds_used)) >= 2) or (len(prosodies_used) >= 2)

    # 9. Visual Beat Binding & Anti-Hollow-Visual check (`episode.json -> visual_beats`)
    visual_beats = visual_beats or []
    hollow_hits: list[str] = []
    code_var_hits: list[str] = []
    vb_missing_fields = 0
    hollow_keywords = ("大字报", "纯文字卡", "汇总表", "自查清单表", "PPT表格", "照片墙", "假波形", "装饰波形", "空壳UI")
    code_var_re = re.compile(r"\b[a-z]+_[a-z0-9_]+\b")
    for idx, vb in enumerate(visual_beats):
        if not isinstance(vb, dict):
            continue
        req = ("cue_anchor", "hero_subject", "visual_verb", "info_gain")
        if any(not str(vb.get(k, "")).strip() for k in req):
            vb_missing_fields += 1
        blob = f"{vb.get('hero_subject', '')} {vb.get('visual_verb', '')} {vb.get('info_gain', '')}"
        for kw in hollow_keywords:
            if kw in blob:
                hollow_hits.append(f"beat#{idx+1}:{kw}")
        for m in code_var_re.findall(blob):
            code_var_hits.append(f"beat#{idx+1}:{m}")

    if vb_missing_fields:
        findings.append(f"{vb_missing_fields} visual_beat(s) omit cue_anchor/hero_subject/visual_verb/info_gain.")
    if hollow_hits:
        findings.append(f"Hollow visual anti-pattern keywords in visual_beats: {', '.join(hollow_hits[:4])}.")
    if code_var_hits:
        findings.append(f"Check whether on-screen variable names are intentional: {', '.join(code_var_hits[:4])}.")

    # 10. Story-Wrapped Numbers, Causal Chain & Sentence Cadence Balance (G15)
    num_pat = re.compile(r"\d+(?:\.\d+)?|[一二三四五六七八九十百千万亿两半]+(?:块|元|万|亿|秒|分|小时|天|年|倍|个|次|成|折|度)")
    story_anchor_pat = re.compile(
        r"(你|我|他|她|老板|同事|客户|朋友|家里|电脑|手机|显卡|服务器|笔记本|桌子|地铁|凌晨|昨晚|早上|下午|"
        r"出门|回家|睡觉|排队|买单|屏幕|窗口|页面|按钮|代码|脚本|邮件|群里|视频|画面|声音|耳朵|手指|大拇指|按下|点开|打开|关掉|跑完)"
    )
    causal_pat = re.compile(r"(因为|所以|导致|结果|靠的是|本质上|换句话说|说白了|原因|只要|一旦|哪怕)")
    year_time_pat = re.compile(r"(20\d{2}年?|去年|今年|明年|上个月|昨晚|凌晨|以前|现在|如今|早年|当年)")

    num_chunks = 0
    wrapped_num_chunks = 0
    bare_streak = 0
    max_bare_streak = 0
    for idx, t in enumerate(texts):
        if num_pat.search(t):
            num_chunks += 1
            neighbor_blob = " ".join(texts[max(0, idx - 1) : min(len(texts), idx + 2)])
            if story_anchor_pat.search(t):
                wrapped_num_chunks += 1
                bare_streak = 0
            elif story_anchor_pat.search(neighbor_blob):
                wrapped_num_chunks += 1
                bare_streak += 1
                max_bare_streak = max(max_bare_streak, bare_streak)
            else:
                bare_streak += 1
                max_bare_streak = max(max_bare_streak, bare_streak)
        else:
            bare_streak = 0

    data_story_wrap_ratio = round(wrapped_num_chunks / max(num_chunks, 1), 3) if num_chunks > 0 else 1.0
    clauses = [c.strip() for t in texts for c in re.split(r"[，。！？；、,.!?;]+", t) if _count_spoken_chars(c) >= 2]
    clause_lens = [_count_spoken_chars(c) for c in clauses]
    short_punch_ratio = round(sum(1 for ln in clause_lens if ln <= 10) / max(len(clause_lens), 1), 3) if clause_lens else 0.0
    causal_per_min = round(len(causal_pat.findall(full_text)) / est_min, 2)
    temporal_anchors = len(year_time_pat.findall(full_text))

    if is_full_a_script:
        if max_bare_streak >= 3:
            warnings.append(f"Bare-number overload risk: {max_bare_streak} consecutive numeric chunks.")
        if len(clause_lens) >= 8 and short_punch_ratio > 0.85:
            warnings.append(f"Over-fragmented staccato clauses risk: short_punch_ratio={short_punch_ratio}.")

    return {
        "template": template_id,
        "metrics": {
            "chunks": len(chunks),
            "max_chunk_chars": max_chunk_chars,
            "prosody_profiles_used": sorted(prosodies_used),
            "has_speed_variation": has_speed_variation,
            "has_dramatic_pause": has_dramatic_pause,
            "visual_beats_count": len(visual_beats),
            "total_chars": total_chars,
            "est_duration_s": est_dur_s,
            "est_rate_cps": rate_cps,
            "listicle_count": len(listicle_hits),
            "listicle_per_min": listicle_per_min,
            "jargon_15s": jargon_15s,
            "jargon_hits_15s": jargon_hits_15s,
            "hook_you_ratio_15s": hook_you_ratio,
            "turn_chunks": turn_chunks,
            "turn_per_min": turn_per_min,
            "turn_markers_matched": turn_hits[:6],
            "max_mid_gap_s": max_mid_gap,
            "end_cta_ratio": end_cta_ratio,
            "end_cta_hits": cta_hits_end,
            "payoff_loop_overlap": payoff_overlap,
            "data_story_wrap_ratio": data_story_wrap_ratio,
            "max_bare_number_streak": max_bare_streak,
            "short_punch_ratio": short_punch_ratio,
            "causal_per_min": causal_per_min,
            "temporal_anchors": temporal_anchors,
        },
        "errors": errors,
        "warnings": warnings,
    }
