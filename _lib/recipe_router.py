"""Pre-production Topic x Style Recipe Router with 5-episode anti-collision (Step 4).

Reads style_atlas_v1.json (and optionally feature_table_v3.jsonl for extended 7-dim
profiles and duration-normalized stats), scores candidate clusters for a given topic,
applies a recency penalty against the last 5 episodes in recipe_history.json, and emits
a complete 7-dimensional production recipe JSON for downstream audio, visual, and audit.
"""
import argparse
import collections
import datetime
import json
import math
import pathlib
import re
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent


def find_file(name: str, explicit: str | None = None) -> pathlib.Path | None:
    if explicit:
        p = pathlib.Path(explicit).expanduser()
        return p if p.exists() else None
    candidates = [
        HERE / name,
        HERE.parent / name,
        pathlib.Path.home() / "assistant-home/work/ai-video" / name,
        pathlib.Path(r"E:\tools\video-ops\v3") / name,
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def bigrams(text: str) -> set[str]:
    clean = re.sub(r"[\s\W_]+", "", text.lower())
    if len(clean) < 2:
        return {clean} if clean else set()
    return {clean[i : i + 2] for i in range(len(clean) - 1)}


def infer_stage_mode(cluster: dict[str, Any]) -> str:
    cid = cluster["cluster_id"]
    if cid == 16:
        return "whiteboard"
    if cid == 4:
        return "threejs_sandbox"
    if cid == 19:
        return "neopop_cards"
    if cid == 18:
        return "dark_geek"
    if cid in (14, 13, 17):
        return "ui_demo"
    if cid == 2:
        return "comic_board"
    pr = cluster.get("param_ranges", {})
    bright = (pr.get("v_bright") or {}).get("p50", 0.5)
    text_blob = " ".join(cluster.get("top_style_tags", []) + cluster.get("top_render_dimensions", []))
    if "3D" in text_blob or "Three.js" in text_blob or "WebGL" in text_blob:
        return "threejs_3d"
    return "light_2d" if bright >= 0.7 else "dark_2d"


# Lightweight structural intent cues linking topic phrasing to style families
INTENT_KEYWORDS: dict[str, list[str]] = {
    "whiteboard": [
        "推导", "公式", "定理", "微积分", "欧拉", "证明", "板书", "白板", "几何",
        "三角函数", "数学", "图解", "一镜到底", "常数", "虚数", "复数", "函数",
        "方程", "导数", "积分", "级数", "线性代数", "概率", "直觉", "为什么",
    ],
    "threejs_sandbox": [
        "物理", "沙盒", "碰撞", "多米诺", "摆", "刚体", "模拟", "3d", "webgl",
        "three", "力学", "弹道", "混沌", "引力", "粒子", "流体", "齿轮", "轨迹",
    ],
    "neopop_cards": [
        "工具", "卡片", "工作流", "saas", "产品", "效率", "对比", "架构", "解耦",
        "原语", "拆解", "流程", "插件", "演示", "教程", "指南", "清单", "套路",
    ],
    "dark_geek": [
        "源码", "上下文", "token", "claude", "agent", "系统", "极客", "底层",
        "调试", "终端", "ide", "架构图", "内存", "并发", "协议",
    ],
}


def load_cluster_enrichment(features_path: pathlib.Path | None) -> dict[str, dict[str, Any]]:
    if not features_path or not features_path.exists():
        return {}
    by_id: dict[str, dict[str, Any]] = {}
    with features_path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                row = json.loads(line)
                by_id[row["id"]] = row
    return by_id


def pct_range(vals: list[float]) -> dict[str, float] | None:
    clean = sorted(float(v) for v in vals if v is not None and not math.isnan(v))
    if not clean:
        return None
    n = len(clean)

    def q(p: float) -> float:
        idx = (n - 1) * p
        lo, hi = int(math.floor(idx)), int(math.ceil(idx))
        return round(clean[lo] + (clean[hi] - clean[lo]) * (idx - lo), 3)

    return {"n": n, "p10": q(0.10), "p50": q(0.50), "p90": q(0.90)}


def cluster_asset_mean(cluster: dict[str, Any]) -> float:
    dist = cluster.get("asset_dependency_dist", {})
    tot = sum(dist.values()) or 1
    return sum(int(k) * v for k, v in dist.items()) / tot


def code_friendly_bonus(cluster: dict[str, Any]) -> float:
    txt = " ".join(cluster.get("top_code_recipes", []) + cluster.get("top_render_dimensions", []))
    code_hits = sum(
        1 for kw in ("HTML", "CSS", "SVG", "Canvas", "Three.js", "WebGL", "Remotion", "Motion", "Manim", "白板", "程序化")
        if kw.lower() in txt.lower()
    )
    return min(0.8, code_hits * 0.22)


def score_clusters(
    atlas: dict[str, Any],
    topic: str,
    aspect: str,
    max_asset_dep: int,
    history: list[dict[str, Any]],
    rows_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    topic_bg = bigrams(topic)
    recent_5 = history[-5:]
    scored = []

    for cl in atlas["clusters"]:
        cid = cl["cluster_id"]
        stage_mode = infer_stage_mode(cl)
        adep_mean = cluster_asset_mean(cl)
        if max_asset_dep < 2 and adep_mean > max_asset_dep + 0.55 and code_friendly_bonus(cl) < 0.35:
            continue

        # 1. Performance prior (clusters without rel, e.g. XHS, get neutral prior 0.55)
        rel_p50 = (cl.get("rel_stats") or {}).get("p50")
        rel_p90 = (cl.get("rel_stats") or {}).get("p90")
        perf_score = 0.55 if rel_p50 is None else max(-0.5, min(1.5, rel_p50 * 0.45 + (rel_p90 or rel_p50) * 0.12))

        # 2. Topic semantic affinity
        corpus = " ".join(
            [cl["auto_label"]]
            + cl.get("top_style_tags", [])
            + cl.get("top_render_dimensions", [])
            + cl.get("top_code_recipes", [])
            + [e.get("one_line_essence", "") for e in cl.get("exemplars", [])]
        )
        for mid in cl.get("member_ids", []):
            r = rows_by_id.get(mid)
            if r:
                mm = r.get("mm", {})
                corpus += " " + str(mm.get("narrative", {}).get("topic_domain", ""))
                corpus += " " + str(mm.get("visual_stage", {}).get("subject_carrier", ""))
                corpus += " " + str(mm.get("open_tags", {}).get("one_line_essence", ""))
        c_bg = bigrams(corpus)
        jaccard = len(topic_bg & c_bg) / max(1, len(topic_bg))
        intent_kws = INTENT_KEYWORDS.get(stage_mode, [])
        intent_hits = sum(1 for kw in intent_kws if kw in topic.lower())
        topic_score = round(jaccard * 1.4 + min(1.2, intent_hits * 0.42), 4)

        # 3. Engineering & aspect fit
        vert_ratio = (cl.get("param_ranges") or {}).get("vertical_ratio", 0.5)
        aspect_adj = 0.0
        if aspect == "16:9":
            aspect_adj = 0.35 if vert_ratio <= 0.35 else -0.85
        elif aspect == "9:16":
            aspect_adj = 0.35 if vert_ratio >= 0.65 else (-0.85 if vert_ratio < 0.25 else 0.0)
        code_adj = code_friendly_bonus(cl) if max_asset_dep <= 1 else 0.0
        if adep_mean > 1.5 and max_asset_dep <= 1:
            code_adj -= 0.7

        # 4. Last-5 anti-collision penalty
        collision_pen = 0.0
        collision_reasons = []
        for idx_from_end, h in enumerate(reversed(recent_5)):
            recency_w = 1.0 - idx_from_end * 0.15  # 1.0, 0.85, 0.70, 0.55, 0.40
            if h.get("cluster_id") == cid:
                p = round(2.2 * recency_w, 3)
                collision_pen += p
                collision_reasons.append(f"cluster#{cid} used {idx_from_end+1} ep(s) ago (-{p})")
            elif h.get("stage_mode") == stage_mode and idx_from_end < 3:
                p = round(0.55 * recency_w, 3)
                collision_pen += p
                collision_reasons.append(f"stage_mode={stage_mode} used {idx_from_end+1} ep(s) ago (-{p})")

        total = round(perf_score + topic_score + aspect_adj + code_adj - collision_pen, 4)
        scored.append({
            "cluster_id": cid,
            "auto_label": cl["auto_label"],
            "stage_mode": stage_mode,
            "score": total,
            "breakdown": {
                "perf_score": round(perf_score, 3),
                "topic_score": topic_score,
                "aspect_adj": aspect_adj,
                "code_adj": round(code_adj, 3),
                "collision_penalty": round(collision_pen, 3),
                "collision_reasons": collision_reasons,
            },
            "cluster": cl,
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored


def build_recipe(
    candidate: dict[str, Any],
    topic: str,
    aspect: str,
    episode_id: str,
    rows_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    cl = candidate["cluster"]
    cid = cl["cluster_id"]
    stage_mode = candidate["stage_mode"]
    pr = cl["param_ranges"]

    # Pick aspect based on explicit choice or cluster vertical_ratio
    if aspect in ("16:9", "9:16"):
        chosen_aspect = aspect
    else:
        chosen_aspect = "9:16" if pr.get("vertical_ratio", 0.0) >= 0.5 else "16:9"
    width, height = (1080, 1920) if chosen_aspect == "9:16" else (1920, 1080)

    # Aggregate 7-dim mm exemplars & duration-normalized audio_drop_per_min if available
    mems = [rows_by_id[mid] for mid in cl.get("member_ids", []) if mid in rows_by_id]
    drop_rates = []
    for m in mems:
        dur = float((m.get("meta") or {}).get("duration_sec") or 0)
        dc = (m.get("obj") or {}).get("audio_drop_count")
        if dur > 3 and dc is not None:
            drop_rates.append(float(dc) / (min(dur, 180.0) / 60.0))

    bucket_targets = dict(pr)
    if drop_rates:
        bucket_targets["audio_drop_per_min"] = pct_range(drop_rates)

    # Extract dominant narrative / visual / audio templates from top member
    top_mm = (mems[0].get("mm") or {}) if mems else {}
    rate_p50 = (pr.get("asr_rate_active") or {}).get("p50", 3.8) or 0.0
    bpm_p50 = round((pr.get("a_bpm") or {}).get("p50", 100.0) or 100.0, 1)
    snr_p50 = (pr.get("a_voice_snr_proxy") or {}).get("p50", 10.0) or 10.0

    # Style-specific decoupling knobs (eliminates hardcoded TelemetryHud / 128 BPM / 0.16s pause)
    stage_presets = {
        "whiteboard": {
            "backdrop_mode": "whiteboard",
            "hud_mode": "none",
            "subtitle_mode": "minimal_ink",
            "color_palette": {"bg": "#FFFFFF", "fg": "#111827", "accent": "#DC2626", "secondary": "#2563EB", "highlight": "#FEF08A"},
            "bgm_style": "whiteboard_acoustic",
            "bgm_gain_db": -31.0,
            "duck_depth": 0.78,
            "sfx_paradigm": "chalk_pen",
            "pause_policy": {"mode": "preserve_natural", "min_gap": 0.05, "long_gap_threshold": 0.38, "long_gap_scale": 1.0, "max_gap": 1.25},
            "tts_speed": 0.96,
            "instruct_prompt": "You are a helpful assistant. 用温和娓娓道来、启发思考的中文板书讲故事语气讲解，语速适中、重点推演处自然停顿留白<|endofprompt|>",
            "ace_step_caption": f"minimal warm felt piano and soft acoustic harmonics, curious intellectual storytelling, calm intimate room, {int(bpm_p50)} bpm, no drums, no vocals",
            "transition_sec": 0.0,
        },
        "threejs_sandbox": {
            "backdrop_mode": "sandbox_studio",
            "hud_mode": "none",
            "subtitle_mode": "stroke_dark",
            "color_palette": {"bg": "#0F172A", "fg": "#F8FAFC", "accent": "#F59E0B", "secondary": "#38BDF8", "highlight": "#FDE047"},
            "bgm_style": "sandbox_foley",
            "bgm_gain_db": -26.0,
            "duck_depth": 0.55,
            "sfx_paradigm": "physics_impact",
            "pause_policy": {"mode": "preserve_natural", "min_gap": 0.05, "long_gap_threshold": 0.35, "long_gap_scale": 1.0, "max_gap": 2.0},
            "tts_speed": 1.02,
            "instruct_prompt": "You are a helpful assistant. 用冷静克制、充满现场观察感的简短中文科技旁白语气解说，干净利落<|endofprompt|>",
            "ace_step_caption": f"minimal atmospheric low synth pulse and subtle mechanical tension, clean spacious mix, {int(bpm_p50)} bpm, no vocals",
            "transition_sec": 0.0,
        },
        "neopop_cards": {
            "backdrop_mode": "neopop_paper",
            "hud_mode": "neopop_header",
            "subtitle_mode": "capsule_pill",
            "color_palette": {"bg": "#F6F4EC", "fg": "#111827", "accent": "#C8FF2E", "secondary": "#FF6B35", "highlight": "#C8FF2E"},
            "bgm_style": "neopop_groove",
            "bgm_gain_db": -25.0,
            "duck_depth": 0.72,
            "sfx_paradigm": "ui_pop",
            "pause_policy": {"mode": "tight_punchy", "min_gap": 0.04, "long_gap_threshold": 0.42, "long_gap_scale": 0.65, "max_gap": 0.38},
            "tts_speed": 1.08,
            "instruct_prompt": "You are a helpful assistant. 用明快利落、充满现代产品演示和干货效率感的中文口播语气讲解，咬字干脆有活力<|endofprompt|>",
            "ace_step_caption": f"upbeat modern SaaS product demo groove, crisp marimba plucks and light muted bass, bright clean electronic minimal, {int(bpm_p50)} bpm, no vocals",
            "transition_sec": 0.25,
        },
    }
    preset = stage_presets.get(stage_mode, {
        "backdrop_mode": "solid" if (pr.get("v_bright") or {}).get("p50", 0.5) >= 0.65 else "shader_grid",
        "hud_mode": "minimal" if (pr.get("v_bright") or {}).get("p50", 0.5) >= 0.65 else "telemetry",
        "subtitle_mode": "capsule_pill" if chosen_aspect == "9:16" else "minimal_ink",
        "color_palette": {"bg": "#0F172A", "fg": "#F8FAFC", "accent": "#38BDF8", "secondary": "#A855F7", "highlight": "#FDE047"},
        "bgm_style": "neopop_groove" if bpm_p50 < 105 else "electronic_tech",
        "bgm_gain_db": -26.0 if snr_p50 < 12 else -30.0,
        "duck_depth": 0.68,
        "sfx_paradigm": "ui_pop",
        "pause_policy": {"mode": "adaptive", "min_gap": 0.04, "long_gap_threshold": 0.40, "long_gap_scale": 0.85, "max_gap": 0.75},
        "tts_speed": 1.05,
        "instruct_prompt": "You are a helpful assistant. 用清晰自然的中文科普旁白语气讲解<|endofprompt|>",
        "ace_step_caption": f"clean modern documentary instrumental underscore, {int(bpm_p50)} bpm, no vocals",
        "transition_sec": 0.35,
    })

    return {
        "recipe_version": "v3.0",
        "episode_id": episode_id,
        "topic": topic,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "aspect": chosen_aspect,
        "width": width,
        "height": height,
        "fps": 30,
        "selected_cluster": {
            "cluster_id": cid,
            "auto_label": cl["auto_label"],
            "stage_mode": stage_mode,
            "router_score": candidate["score"],
            "breakdown": candidate["breakdown"],
            "rel_stats": cl.get("rel_stats"),
            "top_style_tags": cl.get("top_style_tags", []),
            "exemplars": cl.get("exemplars", []),
        },
        "dimensions": {
            "narrative": {
                "hook_mechanism": (top_mm.get("narrative") or {}).get("hook_mechanism", "直接切入核心问题或视觉奇观"),
                "narrative_topology": (top_mm.get("narrative") or {}).get("narrative_topology", "起承转合递进推导"),
                "ending_mode": (top_mm.get("narrative") or {}).get("ending_mode", "回扣核心规律收束"),
                "target_duration_sec": 24.0,
            },
            "voice": {
                "voice_presence": (top_mm.get("voice") or {}).get("voice_presence", "按流派适配"),
                "target_rate_chars_per_sec": round(float(rate_p50), 2),
                "pause_policy": preset["pause_policy"],
                "tts_speed": preset["tts_speed"],
                "instruct_prompt": preset["instruct_prompt"],
            },
            "audio_design": {
                "bgm_style": preset["bgm_style"],
                "bpm": bpm_p50,
                "bgm_gain_db": preset["bgm_gain_db"],
                "duck_depth": preset["duck_depth"],
                "sfx_paradigm": preset["sfx_paradigm"],
                "audio_dramaturgy": (top_mm.get("audio_design") or {}).get("audio_dramaturgy", "声画同步"),
                "ace_step_caption": preset["ace_step_caption"],
            },
            "direction": {
                "camera_grammar": (top_mm.get("direction") or {}).get("camera_grammar", "按流派运镜"),
                "motion_driver": (top_mm.get("direction") or {}).get("motion_driver", "图形与主体物理驱动"),
                "transition_logic": (top_mm.get("direction") or {}).get("transition_logic", "平滑承接"),
                "target_cuts_per_min": (pr.get("cuts_per_min") or {}).get("p50", 0.0),
                "transition_sec": preset["transition_sec"],
            },
            "visual_stage": {
                "stage_mode": stage_mode,
                "backdrop_mode": preset["backdrop_mode"],
                "hud_mode": preset["hud_mode"],
                "render_dimension": (cl.get("top_render_dimensions") or [""])[0],
                "color_palette": preset["color_palette"],
            },
            "typography_cover": {
                "typography_style": (top_mm.get("typography_cover") or {}).get("typography_style", "高对比无衬线体"),
                "subtitle_mode": preset["subtitle_mode"],
                "highlight_craft": (top_mm.get("typography_cover") or {}).get("highlight_craft", "荧光色/局部对比强调"),
                "safe_zone_policy": "vertical_edge_clear" if chosen_aspect == "9:16" else "full_frame_clean",
            },
            "engineering": {
                "code_harness_recipe": (cl.get("top_code_recipes") or [""])[0],
                "asset_dependency": (top_mm.get("engineering") or {}).get("asset_dependency", 0),
                "reusable_primitives": (top_mm.get("engineering") or {}).get("reusable_primitives", []),
            },
        },
        "bucket_targets": bucket_targets,
    }


def main():
    ap = argparse.ArgumentParser(description="Route topic to emergent Style Atlas cluster with 5-ep anti-collision.")
    ap.add_argument("--topic", required=True, help="Video topic or title idea")
    ap.add_argument("--episode-id", default="ep-draft", help="Episode identifier (e.g. 010-whiteboard-euler)")
    ap.add_argument("--aspect", choices=("auto", "16:9", "9:16"), default="auto")
    ap.add_argument("--max-asset-dep", type=int, choices=(0, 1, 2), default=1, help="Max allowed asset dependency (1 favors pure-code)")
    ap.add_argument("--cluster-id", type=int, default=None, help="Explicitly override target cluster ID")
    ap.add_argument("--atlas", default=None, help="Path to style_atlas_v1.json")
    ap.add_argument("--features", default=None, help="Path to feature_table_v3.jsonl")
    ap.add_argument("--history", default=None, help="Path to recipe_history.json")
    ap.add_argument("--commit", action="store_true", help="Append routed recipe to history file")
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--out", default=None, help="Output path for recipe JSON")
    args = ap.parse_args()

    atlas_path = find_file("style_atlas_v1.json", args.atlas)
    if not atlas_path:
        raise FileNotFoundError("style_atlas_v1.json not found")
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    feat_path = find_file("feature_table_v3.jsonl", args.features)
    rows_by_id = load_cluster_enrichment(feat_path)

    hist_path = pathlib.Path(args.history).expanduser() if args.history else (atlas_path.parent / "recipe_history.json")
    history = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else []

    ranked = score_clusters(atlas, args.topic, args.aspect, args.max_asset_dep, history, rows_by_id)
    if args.cluster_id is not None:
        all_ranked = score_clusters(atlas, args.topic, args.aspect, 2, history, rows_by_id)
        matches = [c for c in all_ranked if c["cluster_id"] == args.cluster_id]
        if not matches:
            raise ValueError(f"Cluster #{args.cluster_id} not found in atlas")
        chosen = matches[0]
    else:
        chosen = ranked[0]

    hist_tags = [f"#{h.get('cluster_id')}({h.get('episode_id')})" for h in history[-5:]]
    print(f"Topic: {args.topic}")
    print(f"History window (last {min(5, len(history))}): {hist_tags}")
    print(f"Top-{args.top_k} candidates:")
    for i, c in enumerate(ranked[: args.top_k], 1):
        bd = c["breakdown"]
        pen_note = f" | pen={bd['collision_penalty']} {bd['collision_reasons']}" if bd["collision_penalty"] else ""
        print(f"  {i}. Cluster #{c['cluster_id']:2d} [{c['stage_mode']}] score={c['score']:+.3f} (perf={bd['perf_score']}, topic={bd['topic_score']}, aspect={bd['aspect_adj']}, code={bd['code_adj']}{pen_note}) | {c['auto_label']}")

    recipe = build_recipe(chosen, args.topic, args.aspect, args.episode_id, rows_by_id)
    if args.out:
        out_p = pathlib.Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(recipe, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved recipe -> {out_p}")

    if args.commit:
        history.append({
            "episode_id": args.episode_id,
            "topic": args.topic,
            "cluster_id": chosen["cluster_id"],
            "stage_mode": chosen["stage_mode"],
            "aspect": recipe["aspect"],
            "timestamp": recipe["generated_at"],
        })
        hist_path.parent.mkdir(parents=True, exist_ok=True)
        hist_path.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Committed episode '{args.episode_id}' (Cluster #{chosen['cluster_id']}) -> {hist_path}")


if __name__ == "__main__":
    main()
