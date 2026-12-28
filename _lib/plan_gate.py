"""Pre-render 3-layer code gate (V4) + legacy distribution experiment review.

Backward compatibility:
- Preserves `METRICS`, `template()`, and `review(ep, plan)` untouched for legacy callers.

V4 Pre-Render Gate (`pre_render_gate(ep, profile_name_or_cfg)`):
- Layer 1 (`score_slideshow_risk`): Anti-PPT heuristic. Only explicit profiles enforce it.
- Layer 2 (`check_variation_and_bans`): Shot diversity, static-shot ratio, AI lazy phrases,
  metaphor whitelist, pause-lock rule, and Profile's 6 forbidden-lexicon regex categories.
- Layer 3 (`verify_scene_pacing`): Frame/second-level alignment assertion between narration
  cues (`audio.cues` / `script`) and visual beats (`visual_beats` / `scenes`).
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys
from collections import Counter
from typing import Any

METRICS = {
    'bili': ['bounce3_pct', 'avg_max_progress_pct', 'collect', 'follow'],
    'youtube': ['ctr_pct', 'avg_watch_s', 'follow'],
    'kuaishou': ['finish5_pct', 'bounce2_pct', 'completion_pct', 'avg_watch_s', 'follow'],
    'zhihu': ['read', 'collect', 'agree', 'comment'],
}


def template():
    return dict(
        first_frame=None,
        promise=None,
        proof=None,
        proof_s=None,
        action=None,
        action_s=None,
        silent_recall=None,
        release_tests=[
            dict(
                platform=None,
                variant=None,
                control=None,
                change=None,
                primary=None,
                guardrail=None,
                window_h=None,
                distribution=None,
                stop_rule=None,
            )
        ],
    )


def review(ep, plan):
    errors = []
    tips = []

    def valid(x):
        return isinstance(x, str) and len(x.strip()) > 0

    def number(x):
        return type(x) in (float, int) and math.isfinite(x) and x >= 0

    for k in ('first_frame', 'promise', 'proof', 'action', 'silent_recall'):
        if not valid(plan.get(k)):
            errors.append('补 ' + k)
    a, b = plan.get('proof_s'), plan.get('action_s')
    if not number(a) or not number(b) or a > b:
        errors.append('核对首次可观察变化和兑现秒位')
    else:
        target = (ep.get('narrative') or {}).get('target_dur_s')
        if number(target) and b > target:
            tips.append('兑现晚于计划片长，核实际时间轴')
    tests = plan.get('release_tests')
    if not isinstance(tests, list) or not tests:
        return errors + ['缺平台实验'], tips
    seen = set()
    for x in tests:
        if not isinstance(x, dict):
            errors.append('实验格式')
            continue
        p = x.get('platform')
        if not valid(p) or p not in METRICS:
            errors.append('核平台')
            continue
        if p in seen:
            errors.append('同平台一次只登记一个主实验')
        seen.add(p)
        for k in ('variant', 'control', 'change', 'stop_rule', 'distribution'):
            if not valid(x.get(k)):
                errors.append(p + ' 补 ' + k)
        if x.get('control') == x.get('variant'):
            errors.append(p + ' 对照与改版相同')
        if not number(x.get('window_h')) or x['window_h'] == 0:
            errors.append(p + ' 缺观察窗口')
        if x.get('primary') == x.get('guardrail') or any(
            x.get(k) not in METRICS[p] for k in ['primary', 'guardrail']
        ):
            errors.append(p + ' 核对平台主指标和保护指标')
        if p == 'kuaishou' and number(a) and a > 5:
            tips.append('5秒前尚无演示，试验前置结果')
    return errors, tips


DEFAULT_FORBIDDEN_CATEGORIES = [
    {
        "id": "forbid_01_marketing_benefit",
        "label": "营销干货承诺",
        "mode": "zero_tolerance",
        "regex": r"(保姆级|手把手|免费领|白嫖|绝密|神器|全网最全|干货满满|吐血整理|零基础速成|赶紧码住|抄作业)",
    },
    {
        "id": "forbid_03_clickbait_counterintuitive",
        "label": "震惊体伪反常识",
        "mode": "zero_tolerance",
        "regex": r"(颠覆.*认知|你以为.*错|99%的人都不知道|细思极恐|惊天秘密|千万别再)",
    },
    {
        "id": "forbid_04_emotion_bombing",
        "label": "情绪轰炸词",
        "mode": "zero_tolerance",
        "regex": r"(炸裂|杀疯|彻底疯狂|震惊|史诗级|吊打|封神|闭眼冲)",
    },
    {
        "id": "forbid_05_first15s_jargon_dump",
        "label": "前15秒术语轰炸",
        "mode": "first_15s_en_jargon_cap",
        "max_count": 2,
        "regex": r"\b[A-Z]{2,}[A-Za-z0-9-]*\b",
    },
    {
        "id": "forbid_06_empty_opening_filler",
        "label": "废话开场与复读标题",
        "mode": "zero_tolerance",
        "regex": r"(哈喽大家好|欢迎来到我的频道|话不多说|本期视频我们来聊)",
    },
]

DEFAULT_GENERIC_PHRASES = (
    "futuristic",
    "sleek design",
    "stunning",
    "modern ui",
    "cyberpunk glow",
    "赛博霓虹",
    "科技感卡片",
    "毛玻璃面板",
)


def _extract_scenes(ep: dict[str, Any]) -> list[dict[str, Any]]:
    for key in ("scene_plan", "scenes", "storyboard"):
        val = ep.get(key)
        if isinstance(val, list) and val:
            return [s for s in val if isinstance(s, dict)]
    return []


def score_slideshow_risk(scenes: list[dict[str, Any]]) -> dict[str, Any]:
    """Layer 1: Anti-PPT risk scorer (0.0 to 5.0; >= 4.0 blocks render)."""
    if not scenes:
        return {
            "score": 5.0,
            "blocked": True,
            "dimensions": {"empty_plan": 5.0},
            "reasons": ["scene_plan is empty"],
        }

    n = len(scenes)
    types = [str(s.get("visual_type") or s.get("metaphor") or s.get("type") or "unknown") for s in scenes]
    shots = [str(s.get("shot_size") or s.get("camera") or "medium") for s in scenes]

    # 1. Repetition: dominant visual type + consecutive identical types
    top_type_ratio = Counter(types).most_common(1)[0][1] / n
    consec_same = sum(1 for i in range(1, n) if types[i] == types[i - 1]) / max(1, n - 1)
    repetition = min(5.0, (top_type_ratio * 3.0 + consec_same * 2.5))

    # 2. Decorative visuals: missing information_role / shot_intent
    missing_intent = sum(
        1 for s in scenes if not (s.get("shot_intent") or s.get("information_role") or s.get("narrative_role"))
    ) / n
    decorative = min(5.0, missing_intent * 5.0)

    # 3. Typography overreliance: pure text cards without physical metaphor/evidence
    text_only = sum(
        1 for s in scenes
        if str(s.get("visual_type") or s.get("metaphor") or "").lower() in ("text_card", "bullet_list", "title_slide", "css_card")
    ) / n
    typo_over = min(5.0, text_only * 5.5)

    # 4. Weak shot variety
    shot_unique_ratio = len(set(shots)) / min(n, 4)
    weak_variety = min(5.0, max(0.0, (1.0 - shot_unique_ratio) * 5.0))

    score = round(0.32 * repetition + 0.26 * decorative + 0.24 * typo_over + 0.18 * weak_variety, 2)
    reasons: list[str] = []
    if repetition >= 3.5:
        reasons.append(f"high visual_type repetition ({repetition:.1f}/5)")
    if decorative >= 3.0:
        reasons.append(f"scenes missing shot_intent/information_role ({int(missing_intent * 100)}%)")
    if typo_over >= 2.5:
        reasons.append(f"typography/CSS-card overreliance ({int(text_only * 100)}%)")
    if weak_variety >= 3.5:
        reasons.append(f"monotonous shot sizes ({len(set(shots))} unique)")

    return {
        "score": score,
        "blocked": score >= 4.0,
        "dimensions": {
            "repetition": round(repetition, 2),
            "decorative_visuals": round(decorative, 2),
            "typography_overreliance": round(typo_over, 2),
            "weak_shot_variety": round(weak_variety, 2),
        },
        "reasons": reasons,
    }


def check_variation_and_bans(
    ep: dict[str, Any],
    scenes: list[dict[str, Any]],
    profile_cfg: dict[str, Any] | None = None,
) -> tuple[list[str], list[str]]:
    """Layer 2: Shot variation, static ratio, AI lazy phrases, metaphor whitelist, & 6 ban regexes."""
    errors: list[str] = []
    warnings: list[str] = []

    n = len(scenes)
    if n >= 3:
        shots = [str(s.get("shot_size") or "medium") for s in scenes]
        top_shot, top_cnt = Counter(shots).most_common(1)[0]
        if top_cnt / n > 0.65:
            warnings.append(f"single shot_size '{top_shot}' occupies {top_cnt}/{n} (>65%)")
        run = 1
        for i in range(1, n):
            if shots[i] == shots[i - 1]:
                run += 1
                if run >= 4:
                    errors.append(f"consecutive identical shot_size '{shots[i]}' >= 4 at scene #{i + 1}")
                    break
            else:
                run = 1

        static_cnt = sum(1 for s in scenes if str(s.get("motion") or "").lower() in ("static", "none"))
        if static_cnt / n > 0.60:
            errors.append(f"static scenes {static_cnt}/{n} exceed 60% cap")

    # Anti-CSS card & generic phrase check
    anti_rules = (profile_cfg or {}).get("anti_css_card_rules") or {}
    generic_phrases = tuple(anti_rules.get("forbid_generic_phrases") or DEFAULT_GENERIC_PHRASES)
    whitelist = set((profile_cfg or {}).get("metaphor_whitelist") or [])
    max_hanzi = int(((profile_cfg or {}).get("typography") or {}).get("max_hanzi_per_screen", 35))

    generic_hits = 0
    for idx, sc in enumerate(scenes):
        blob = json.dumps(sc, ensure_ascii=False).lower()
        if any(p.lower() in blob for p in generic_phrases):
            generic_hits += 1
        metaphor = sc.get("metaphor")
        if whitelist and metaphor and metaphor not in whitelist and metaphor != "dark_chapter_card":
            warnings.append(f"scene #{idx + 1} metaphor '{metaphor}' not in profile whitelist")
        on_screen = str(sc.get("on_screen_text") or "")
        hanzi_cnt = len(re.findall(r"[\u4e00-\u9fff]", on_screen))
        if hanzi_cnt > max_hanzi:
            errors.append(f"scene #{idx + 1} on_screen_text has {hanzi_cnt} hanzi (max {max_hanzi})")
        # Pause-lock check: if scene marks a breath/pause window, must not cut during pause
        if sc.get("has_pause_window") and sc.get("cut_during_pause"):
            errors.append(f"scene #{idx + 1} violates X_pause_visual_shift: cut_during_pause is forbidden")

    if n > 0 and generic_hits / n >= 0.30:
        errors.append(f"generic/CSS-card lazy phrases in {generic_hits}/{n} scenes (>=30%)")

    # Script / narration forbidden-lexicon 6-category check
    cues = _extract_cues(ep)
    full_text = "\n".join(c["text"] for c in cues) if cues else str(ep.get("script_text") or "")
    first_15s_text = "\n".join(c["text"] for c in cues if c["t0"] < 15.0) if cues else full_text[:120]
    dur_min = max(0.25, _estimate_duration_s(ep, cues, scenes) / 60.0)

    forbid_cats = (((profile_cfg or {}).get("narrative") or {}).get("forbidden_categories")) or DEFAULT_FORBIDDEN_CATEGORIES
    for cat in forbid_cats:
        pat = cat.get("regex")
        if not pat:
            continue
        mode = cat.get("mode", "zero_tolerance")
        label = cat.get("label") or cat.get("id")
        if mode == "zero_tolerance":
            hits = re.findall(pat, full_text)
            if hits:
                errors.append(f"forbidden [{label}] hit {len(hits)}x: {hits[:4]}")
        elif mode == "rate_limit":
            hits = re.findall(pat, full_text)
            rate = len(hits) / dur_min
            cap = float(cat.get("max_per_min", 1.2))
            if rate > cap:
                errors.append(f"forbidden [{label}] rate {rate:.2f}/min > {cap}/min ({len(hits)} hits)")
        elif mode == "first_15s_en_jargon_cap":
            hits = sorted(set(re.findall(pat, first_15s_text)))
            cap = int(cat.get("max_count", 2))
            if len(hits) > cap:
                errors.append(f"forbidden [{label}] {len(hits)} EN acronyms in first 15s (max {cap}): {hits}")

    return errors, warnings


def _extract_cues(ep: dict[str, Any]) -> list[dict[str, Any]]:
    raw = (ep.get("audio") or {}).get("cues") or ep.get("cues") or []
    out: list[dict[str, Any]] = []
    for i, c in enumerate(raw):
        if not isinstance(c, dict):
            continue
        t0 = c.get("t0", c.get("start", c.get("t")))
        t1 = c.get("t1", c.get("end", (t0 + 2.0) if isinstance(t0, (int, float)) else None))
        if isinstance(t0, (int, float)):
            out.append({
                "id": c.get("id") or f"cue_{i}",
                "t0": float(t0),
                "t1": float(t1) if isinstance(t1, (int, float)) else float(t0) + 2.0,
                "text": str(c.get("text") or ""),
            })
    return out


def _estimate_duration_s(ep: dict[str, Any], cues: list[dict[str, Any]], scenes: list[dict[str, Any]]) -> float:
    for cand in (
        ep.get("durationSec"),
        (ep.get("narrative") or {}).get("target_dur_s"),
    ):
        if isinstance(cand, (int, float)) and cand > 0:
            return float(cand)
    max_t = 0.0
    for c in cues:
        max_t = max(max_t, c["t1"])
    for s in scenes:
        for k in ("t1", "end", "t_end"):
            if isinstance(s.get(k), (int, float)):
                max_t = max(max_t, float(s[k]))
    return max_t if max_t > 0 else 60.0


def verify_scene_pacing(
    ep: dict[str, Any],
    scenes: list[dict[str, Any]],
    tolerance_s: float = 1.5,
    max_tail_freeze_s: float = 5.0,
) -> tuple[list[str], list[str]]:
    """Layer 3: Assert narration cues align with visual landmarks and don't overflow/freeze."""
    errors: list[str] = []
    warnings: list[str] = []

    cues = _extract_cues(ep)
    landmarks: list[float] = []
    for vb in ep.get("visual_beats") or []:
        if isinstance(vb, dict) and isinstance(vb.get("t"), (int, float)):
            landmarks.append(float(vb["t"]))
        elif isinstance(vb, (int, float)):
            landmarks.append(float(vb))
    for sc in scenes:
        for k in ("t0", "t", "start"):
            if isinstance(sc.get(k), (int, float)):
                landmarks.append(float(sc[k]))
                break
        for sub in sc.get("beats") or []:
            if isinstance(sub, dict) and isinstance(sub.get("t"), (int, float)):
                landmarks.append(float(sub["t"]))
            elif isinstance(sub, (int, float)):
                landmarks.append(float(sub))

    if not cues or not landmarks:
        if cues and not landmarks:
            warnings.append("narration cues present but no visual landmarks/timestamps to align")
        return errors, warnings

    landmarks = sorted(set(landmarks))
    scene_dur = _estimate_duration_s(ep, cues, scenes)

    off_count = 0
    for c in cues:
        closest = min(landmarks, key=lambda lm: abs(lm - c["t0"]))
        delta = closest - c["t0"]
        if abs(delta) > tolerance_s:
            off_count += 1
            if off_count <= 5:
                errors.append(
                    f"cue {c['id']} @ {c['t0']:.2f}s off by {delta:+.2f}s (nearest visual landmark {closest:.2f}s, tol ±{tolerance_s}s)"
                )
    if off_count > 5:
        errors.append(f"...and {off_count - 5} more misaligned cues")

    last_lm = landmarks[-1]
    if last_lm > scene_dur + 0.5:
        errors.append(f"visual landmarks overflow duration by {last_lm - scene_dur:.2f}s")
    elif scene_dur - last_lm > max_tail_freeze_s:
        warnings.append(f"last visual landmark ends {scene_dur - last_lm:.2f}s before video end (risk of tail freeze)")

    return errors, warnings


def pre_render_gate(
    ep: dict[str, Any],
    profile: str | dict[str, Any] | None = None,
    tolerance_s: float = 1.5,
) -> dict[str, Any]:
    """Run all 3 pre-render layers and return structured verdict."""
    profile_cfg: dict[str, Any] | None = None
    if isinstance(profile, dict):
        profile_cfg = profile
    elif isinstance(profile, str) and profile and profile not in ("floor_only", "tier1_only", "default", "none"):
        from profiles.loader import load_profile
        profile_cfg = load_profile(profile)

    scenes = _extract_scenes(ep)
    if profile_cfg is None:
        l1 = dict(score=None, blocked=not scenes, dimensions={}, reasons=[] if scenes else ["scene_plan is empty"])
        l2_err, l2_warn = [], []
    else:
        l1 = score_slideshow_risk(scenes)
        l2_err, l2_warn = check_variation_and_bans(ep, scenes, profile_cfg)
    l3_err, l3_warn = verify_scene_pacing(ep, scenes, tolerance_s=tolerance_s)
    all_errors = l2_err + l3_err
    if l1["blocked"]:
        label = f"slideshow_risk={l1['score']}/5.0 (>=4.0): " if profile_cfg is not None else ""
        all_errors.insert(0, label + "; ".join(l1["reasons"]))
    all_warnings = l2_warn + l3_warn
    return {
        "ok": len(all_errors) == 0,
        "profile": (profile_cfg or {}).get("id", "default"),
        "layer1_slideshow_risk": l1,
        "layer2_errors": l2_err,
        "layer2_warnings": l2_warn,
        "layer3_errors": l3_err,
        "layer3_warnings": l3_warn,
        "errors": all_errors,
        "warnings": all_warnings,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="V4 Pre-render 3-layer code gate")
    ap.add_argument("episode_json", help="Path to episode.json / plan.json")
    ap.add_argument("--profile", default="floor_only", help="Check plan and timing. Explicit profiles also enforce their style rules.")
    ap.add_argument("--tolerance", type=float, default=1.5, help="Cue-to-visual alignment tolerance (s)")
    ap.add_argument("--strict", action="store_true", help="Exit 2 on any blocking error")
    args = ap.parse_args()

    ep = json.loads(pathlib.Path(args.episode_json).read_text(encoding="utf-8"))
    res = pre_render_gate(ep, profile=args.profile, tolerance_s=args.tolerance)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if args.strict and not res["ok"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
