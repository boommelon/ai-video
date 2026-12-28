#!/usr/bin/env python3
"""Optional adaptive design scaffold and asset provenance checks."""
from __future__ import annotations

import re
from typing import Any

# Legacy design references. Opt in to strict comparisons with flex_aesthetics=false.
INVARIANTS: dict[str, Any] = {
    "max_focal_groups": 3,
    "min_whitespace_ratio": 0.45,
    "max_semantic_colors": 3,
    "min_semantic_colors": 1,
    "min_silence_beat_s": 0.35,
    "max_silence_beat_s": 1.65,
    "max_pure_css_geometry_ratio_a_line": 0.35,
    "min_primary_sources_a_line": 2,
}

# Valid hybrid visual asset classes distilled from cxy_5238 & Waymark top benchmarks
VALID_ASSET_CLASSES = (
    "real_archival_photo",     # 真实实拍/历史照片（必打 `资料画面：...`）
    "screen_recording",        # 真机高清脱敏录屏/终端实录
    "ai_realistic_scene",      # AI 写实纪实场景图（必打 `AI 示意`）
    "archival_document_card",  # 拟物纸质一手文献/财报/法条/论文卡（带逐词荧光笔）
    "geojson_map",             # 真实省级/城市级 GeoJSON 地图
    "data_math_panel",         # 克制算账/流向推导面板（<=30%）
    "skia_vector_character",   # V5 武器库 ①：Skia 波普矢量角色与几何道具动画
    "mixed_media_skia_hud",    # V5 武器库 ②：实景/视频 × Skia 破次元混媒 HUD / 伪系统破屏
    "three_shader_sim",        # V5 武器库 ④：3D / GLSL / 物理仿真舞台
    "ai_multishot_video",      # V5.2 武器库 ⑥：AI 多镜拆解 × 视频模型逐镜生成真动态镜头
)

# Anti-pattern phrases indicating decorative/PPT thinking or abstract screensaver / slowmo padding
DECORATIVE_BANNED_RE = re.compile(
    r"(大字报|复读字幕|装饰波形|空壳\s*UI|假进度条|邮票拼贴|PPT\s*汇总|信息卡片堆砌|无意义闪烁|纯抽象屏保|黑底转圈粒子|慢放凑时长|倒放循环注水)",
    re.IGNORECASE,
)

# B-line cross-genre Vibe Coding archetypes (distilled from 17 cross-platform top benchmarks)
# Covers 5 non-overlapping categories across 2 visual-kinetic paradigms:
#   - one_shot_sim: zero hard cuts, 70-90% whitespace, center-focused physics/emergence + sound-on-event
#   - beat_cut_vibe: fast beat-locked cuts (first_cut_t<=3s, cut_on_beat>=0.35), high-contrast 3D/Shader/kinetic
B_VIBE_ARCHETYPES: dict[str, dict[str, Any]] = {
    "physics_rhythm": {
        "label": "物理弹球/摆钟音乐卡点",
        "paradigm": "one_shot_sim",
        "min_whitespace_ratio": 0.70,
        "visual_arc": "极简规则一眼看懂 → 实体碰撞直接演奏鼓点/旋律 → 复杂度与多巴胺逐级叠加",
        "audio_rule": "零多余口播；每次碰撞/折返精确触发物理 Foley 或 MIDI 音符（a_onset_rate >= 1.5/s）",
        "keywords": ("弹球", "节拍", "鼓点", "音乐", "旋律", "节奏", "音律", "共振", "ball", "rhythm", "polyrhythm", "drum", "beat"),
    },
    "emergence_chaos": {
        "label": "数学混沌/分形/生命游戏涌现",
        "paradigm": "one_shot_sim",
        "min_whitespace_ratio": 0.70,
        "visual_arc": "极简单一起点（1条线/1个种子）→ 中段相变裂变 → 高潮失控炸裂或重归完美秩序",
        "audio_rule": "色相编码物理相位差；递进氛围音 + 相变前 0.4s 蓄力静音 + 关键瞬间重音",
        "keywords": ("混沌", "双摆", "分形", "生命游戏", "涌现", "蝴蝶效应", "粒子", "流体", "三体", "引力", "黑洞", "chaos", "fractal", "pendulum", "life", "emergence"),
    },
    "algo_visual": {
        "label": "算法/博弈/系统声画可视化",
        "paradigm": "one_shot_sim",
        "min_whitespace_ratio": 0.60,
        "visual_arc": "纯黑/纯白极简画布 + 1–2 个高反差因果指针 → 高频步进演化直出惊人结论",
        "audio_rule": "音高/脉冲直接映射数组交换或状态跃迁，克制字幕或零说教",
        "keywords": ("算法", "排序", "博弈", "迷宫", "寻路", "茧房", "悖论", "进化", "模拟", "最优", "法则", "sort", "game theory", "algorithm", "paradox"),
    },
    "shader_kinetic": {
        "label": "Shader/3D光影 + 动态排版概念片",
        "paradigm": "beat_cut_vibe",
        "min_whitespace_ratio": 0.60,
        "visual_arc": "第1秒高反差视觉奇观抓停 → 刀刀切在重拍上的 3D/GLSL 转场 → 极简粗体金句收束",
        "audio_rule": "强重拍电子/节奏配乐（cut_on_beat >= 0.35，first_cut_t <= 2.5s），高潮前留 0.35–0.5s 抽空",
        "keywords": ("shader", "glsl", "three", "webgl", "3d", "赛博", "光影", "排版", "发布", "概念", "炫酷", "mv", "kinetic", "launch", "vibe"),
    },
    "emotion_metaphor": {
        "label": "情感隐喻/人生哲思短片",
        "paradigm": "beat_cut_vibe",
        "min_whitespace_ratio": 0.60,
        "visual_arc": "具象物理隐喻（钟摆/硬币/纸鸟/镜湖）→ 关系/心境反转张力 → 留白余韵金句",
        "audio_rule": "高情绪张力配乐 + 反转前 0.4–0.6s 静音抽空 + 克制极简金句（严禁科普说教）",
        "keywords": ("情感", "共鸣", "放手", "控制欲", "走散", "青春", "孤独", "抉择", "人生", "遗憾", "爱", "硬币", "纸鸟", "告别"),
    },
}


def recommend_b_archetype(title: str) -> str:
    """Route a B-line topic to one of the 5 cross-genre Vibe Coding archetypes."""
    t = (title or "").lower()
    best_id = "shader_kinetic"
    best_hits = 0
    for aid, cfg in B_VIBE_ARCHETYPES.items():
        hits = sum(1 for kw in cfg["keywords"] if kw in t)
        if hits > best_hits:
            best_hits = hits
            best_id = aid
    return best_id


def build_adaptive_scaffold(
    title: str,
    line: str = "A",
    narrative_id: str | None = None,
    vibe_archetype: str | None = None,
) -> dict[str, Any]:
    """Keep only user choices and an optional design worksheet."""
    is_b = line.upper() == "B"
    invariants = {"vertical_safe_zone": {"right_pct": 15, "bottom_pct": 20}} if is_b else {}
    scaffold: dict[str, Any] = {
        "mode": "adaptive",
        "topic_seed": title,
        "line": "B" if is_b else "A",
        "narrative_id": narrative_id,
        "world_metaphor": "",
        "material_and_light": "",
        "palette": {"bg": "", "surface": "", "ink": "", "muted": "", "semantic_colors": {}},
        "typography": {},
        "motion_physics": {},
        "invariants": invariants,
        "story_primitives": [],
        "audio_arc": {"mood_progression": "", "silence_beats": [], "foley_cues": []},
    }
    if is_b and vibe_archetype in B_VIBE_ARCHETYPES:
        selected = B_VIBE_ARCHETYPES[vibe_archetype]
        scaffold["vibe_archetype"] = vibe_archetype
        scaffold["vibe_paradigm"] = selected["paradigm"]
        invariants["min_whitespace_ratio"] = selected["min_whitespace_ratio"]
    return scaffold


def audit_design_system(ep: dict[str, Any]) -> dict[str, Any]:
    """Check provenance for any mode, plus opt-in adaptive design metadata."""
    ds = ep.get("design_system")
    ds = ds if isinstance(ds, dict) else {}
    adaptive = ds.get("mode") == "adaptive"
    assets = ds.get("asset_manifest", ep.get("asset_manifest"))
    sources = ds.get("evidence_pack", ep.get("evidence_pack"))
    if not adaptive and assets is None and sources is None:
        return {"enabled": False, "ok": True, "errors": [], "warnings": [], "metrics": {}}

    errors: list[str] = []
    warnings: list[str] = []
    inv = ds.get("invariants") or {}
    strict = inv.get("flex_aesthetics") is False and inv.get("mode") != "custom"
    compare = bool(inv.keys() & {"flex_aesthetics", "min_whitespace_ratio", "max_focal_groups", "max_semantic_colors"})
    findings = errors if strict else warnings
    is_a = str(ep.get("line") or ds.get("line") or "A").upper() == "A"
    pal = ds.get("palette") or {}
    sem_colors = pal.get("semantic_colors", {})
    n_sem = len(sem_colors) if isinstance(sem_colors, dict) else 0
    max_sem = int(inv.get("max_semantic_colors", INVARIANTS["max_semantic_colors"]))
    ws_ratio = float(inv.get("min_whitespace_ratio", INVARIANTS["min_whitespace_ratio"]))
    max_focal = int(inv.get("max_focal_groups", INVARIANTS["max_focal_groups"]))
    primitives = ds.get("story_primitives") or []
    audio_arc = ds.get("audio_arc") or {}
    silence_beats = audio_arc.get("silence_beats") or []
    foley_cues = audio_arc.get("foley_cues") or []
    if adaptive and not isinstance(sem_colors, dict):
        errors.append("design_system.palette.semantic_colors 必须是字典。")
    if adaptive and compare:
        if not str(ds.get("world_metaphor") or "").strip():
            findings.append("design_system.world_metaphor 未填写。")
        if not str(pal.get("bg") or "").strip() or not str(pal.get("ink") or "").strip():
            findings.append("design_system.palette 缺少 bg 或 ink 主底色/主文字色。")
        if not n_sem:
            findings.append("未设置语义色。")
        elif n_sem > max_sem:
            findings.append(f"设置了 {n_sem} 种语义色，超过参考值 {max_sem}。")
        if ws_ratio < INVARIANTS["min_whitespace_ratio"]:
            findings.append(f"设定留白 {ws_ratio:.0%} 低于旧模板参考值 {INVARIANTS['min_whitespace_ratio']:.0%}。")
        if max_focal > INVARIANTS["max_focal_groups"]:
            findings.append(f"设定焦点 {max_focal} 组，超过旧模板参考值 {INVARIANTS['max_focal_groups']}。")
        if len(primitives) < 3:
            findings.append(f"已记录 {len(primitives)} 个动作。")
    if inv.get("require_silence_beat") and not silence_beats:
        warnings.append("本项目配置了静音气口，尚未填写。")

    for idx, item in enumerate(primitives, 1):
        if not isinstance(item, dict):
            errors.append(f"story_primitives[{idx}] 必须是字典。")
            continue
        ent = str(item.get("entity") or "").strip()
        act = str(item.get("physical_action") or "").strip()
        if compare and (not ent or not act):
            findings.append(f"story_primitives[{idx}] 缺少 entity 或 physical_action。")
        component = item.get("component", ent)
        if component in ("EvidenceFullBleed", "EvidenceVS"):
            sides = ("left", "right") if component == "EvidenceVS" else ("media",)
            for side in sides:
                media = item.get(side) or {}
                if not isinstance(media, dict) or not media.get("src") or media.get("kind") not in ("recording", "footage"):
                    errors.append(f"story_primitives[{idx}] {side} 必须提供真机或实拍素材 src 和 kind")
                elif not 0 < len(str(media.get("label") or "").strip()) <= 12:
                    errors.append(f"story_primitives[{idx}] {side} 需要 1–12 字短标题")
            if item.get("card") or item.get("fit", "cover") != "cover":
                errors.append(f"story_primitives[{idx}] 禁止卡片或缩略底图")
        match = DECORATIVE_BANNED_RE.search(f"{ent} {act} {item.get('visual_change', '')}")
        if compare and match:
            findings.append(f"story_primitives[{idx}] 命中旧模板反模式关键词「{match.group(0)}」，请结合画面判断。")

    non_css_count = 0
    if assets is not None and not isinstance(assets, list):
        errors.append("asset_manifest 必须是列表。")
    elif isinstance(assets, list):
        for idx, item in enumerate(assets, 1):
            if not isinstance(item, dict):
                errors.append(f"asset_manifest[{idx}] 必须是字典。")
                continue
            kind = str(item.get("kind") or "").strip()
            badge = str(item.get("provenance_badge") or "").strip()
            if kind in VALID_ASSET_CLASSES and kind != "data_math_panel":
                non_css_count += 1
            if kind == "ai_realistic_scene" and "AI" not in badge.upper():
                errors.append(f"asset_manifest[{idx}] 为 AI 写实场景图，必须声明 provenance_badge='AI 示意'。")
            if kind == "real_archival_photo" and not badge:
                warnings.append(f"asset_manifest[{idx}] 为资料照片，建议注明出处。")
        if compare and is_a and assets and non_css_count / len(assets) < 1 - INVARIANTS["max_pure_css_geometry_ratio_a_line"]:
            findings.append(f"已识别非图表类素材 {non_css_count}/{len(assets)}，请核对是否足以呈现证据。")

    if is_a and sources is not None:
        if not isinstance(sources, list) or not sources:
            errors.append("evidence_pack 需列明实测数据出处。")
        elif len(sources) < INVARIANTS["min_primary_sources_a_line"]:
            warnings.append("仅列出一个出处，请确认可复查所有实测数据。")

    return {
        "enabled": True,
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "semantic_color_count": n_sem,
            "story_primitive_count": len(primitives),
            "silence_beat_count": len(silence_beats),
            "foley_cue_count": len(foley_cues),
            **({"min_whitespace_ratio": ws_ratio, "max_focal_groups": max_focal} if compare else {}),
            "hybrid_non_css_assets": non_css_count,
            "evidence_sources": len(sources) if isinstance(sources, list) else 0,
        },
    }


def format_director_brief(ep: dict[str, Any]) -> str:
    """Render a concise Markdown brief for Remotion/Audio generation from an adaptive design_system."""
    ds = ep.get("design_system") or {}
    pal = ds.get("palette") or {}
    sem = pal.get("semantic_colors") or {}
    sem_str = " · ".join(f"{k}=`{v}`" for k, v in (sem.items() if isinstance(sem, dict) else [])) or "（未填写）"
    w = int(ep.get("width", 1920))
    h = int(ep.get("height", 1080))
    is_b_line = str(ep.get("line") or ds.get("line") or "A").upper() == "B" or h > w
    mode = ds.get("mode", ep.get("design_mode", "preset"))
    lines = [
        f"# 设计简报 · {ep.get('title', ep.get('id', 'Untitled'))}",
        f"- 模式 `{mode}` ｜ 线路 `{'B' if is_b_line else 'A'}` ｜ 画幅 `{w}x{h}`",
    ]
    if is_b_line:
        lines.append("- 竖屏安全区（B 线抖音 9:16）文字避开右侧 15% 与底部 20%。")
    if mode != "adaptive":
        return "\n".join(lines)

    arch_id = ds.get("vibe_archetype")
    if arch_id in B_VIBE_ARCHETYPES:
        paradigm = ds.get("vibe_paradigm") or B_VIBE_ARCHETYPES[arch_id]["paradigm"]
        lines.append(f"- 所选参考 `{arch_id}` ｜ `{paradigm}`")
    for key, label in (("world_metaphor", "场景"), ("material_and_light", "材质与光影")):
        if ds.get(key):
            lines.append(f"- {label} · {ds[key]}")
    if pal.get("bg") or pal.get("ink") or sem:
        lines.append(f"- 底色 `{pal.get('bg', '')}` ｜ 文字 `{pal.get('ink', '')}` ｜ 语义色 {sem_str}")
    for item in ds.get("story_primitives") or []:
        if isinstance(item, dict):
            lines.append(f"- {item.get('beat_id', '')} {item.get('entity', '')} → {item.get('physical_action', '')} {item.get('audio_cue', '')}")
    arc = ds.get("audio_arc") or {}
    for key, label in (("mood_progression", "情绪演进"), ("silence_beats", "静音气口"), ("foley_cues", "音效")):
        if arc.get(key):
            lines.append(f"- {label} · {arc[key]}")
    return "\n".join(lines)
