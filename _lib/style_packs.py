#!/usr/bin/env python3
"""Style Packs & Anti-Collision Visual Router for ai-video (_lib/style_packs.py).

Prevents episode-to-episode visual homogeneity by coupling 5 distinct visual/audio
worldviews with a rolling 5-episode cooldown against `recipe_history.json`.
"""
from __future__ import annotations

import datetime
import json
import pathlib
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_HISTORY = HERE.parent / "recipe_history.json"

STYLE_PACKS: dict[str, dict[str, Any]] = {
    "daylight_bento": {
        "preset": "daylight_bento",
        "name": "日光苹果 Bento 卡片",
        "line": "A",
        "cluster_id": 14,
        "stage_mode": "light_bento",
        "worldview": "明亮浅灰白磨砂画布 + 透视网格 + 高对比圆角 Bento 卡片对照",
        "layout_grammar": "左右对照卡片 / 三栏流程 / 底部黑底胶囊字幕",
        "palette": {
            "bg": "#F4F7FC",
            "surface": "#FFFFFF",
            "ink": "#0F172A",
            "accent": "#10B981",
            "accent2": "#2563EB",
        },
        "subtitle_mode": "capsule_pill",
        "bgm_style": "apple_tech",
        "bpm": 104.0,
        "cover_theme": "daylight",
        "keywords": ["双机", "产品", "对比", "成本", "方案", "部署", "效率", "硬件", "演示"],
    },
    "noir_terminal": {
        "preset": "noir_terminal",
        "name": "暗黑极客终端 × 动能大字报",
        "line": "A",
        "cluster_id": 18,
        "stage_mode": "dark_geek",
        "worldview": "纯黑炭灰终端世界 (#09090B) + 荧光绿/琥珀 CRT 扫描微光 + 无卡片大字动能快切",
        "layout_grammar": "全屏终端实时打字流 + 居中巨字冲击切镜 + 底部命令行状态栏字幕",
        "palette": {
            "bg": "#09090B",
            "surface": "#12151C",
            "ink": "#F8FAFC",
            "accent": "#22C55E",
            "accent2": "#F59E0B",
        },
        "subtitle_mode": "terminal_bar",
        "bgm_style": "electronic_tech",
        "bpm": 118.0,
        "cover_theme": "noir_terminal",
        "keywords": ["代码", "脚本", "命令行", "终端", "生产线", "自动化", "管线", "源码", "agent", "cli", "python"],
    },
    "editorial_neopop": {
        "preset": "editorial_neopop",
        "name": "新波普杂志拼贴风",
        "line": "A",
        "cluster_id": 19,
        "stage_mode": "neopop_cards",
        "worldview": "暖米纸质感底 (#FBF9F4) + 2.5px 粗黑硬边框 + 荧光绿/亮橙硬投影杂志贴纸",
        "layout_grammar": "不对称杂志排版 + 粗黑贴纸弹跳 + 高饱和色块快切（小红书极吸睛）",
        "palette": {
            "bg": "#FBF9F4",
            "surface": "#FFFFFF",
            "ink": "#111111",
            "accent": "#B4F74A",
            "accent2": "#FF5C35",
        },
        "subtitle_mode": "sticker_bold",
        "bgm_style": "neopop_groove",
        "bpm": 94.0,
        "cover_theme": "neopop",
        "keywords": ["小红书", "清单", "工具", "避坑", "自媒体", "内容", "教程", "模板", "副业", "变现", "工作流"],
    },
    "infinite_whiteboard": {
        "preset": "infinite_whiteboard",
        "name": "一镜到底无限白板漫游",
        "line": "A",
        "cluster_id": 16,
        "stage_mode": "whiteboard",
        "worldview": "纯白浅点阵无限画布 + 墨蓝手绘线条 + 荧光笔高亮标注 + 零卡片束缚",
        "layout_grammar": "超大单画布虚拟摄像机平移推拉缩放 + 动态箭头路径绘制 + 极简无框墨水字幕",
        "palette": {
            "bg": "#FFFFFF",
            "surface": "#F8FAFC",
            "ink": "#0F172A",
            "accent": "#1D4ED8",
            "accent2": "#FACC15",
        },
        "subtitle_mode": "minimal_ink",
        "bgm_style": "whiteboard_acoustic",
        "bpm": 96.0,
        "cover_theme": "whiteboard",
        "keywords": ["原理", "架构", "拆解", "底层", "一镜到底", "流程", "图解", "逻辑", "全链路", "怎么"],
    },
    "iso_3d_factory": {
        "preset": "iso_3d_factory",
        "name": "3D 等距数字工厂",
        "line": "A",
        "cluster_id": 4,
        "stage_mode": "threejs_sandbox",
        "worldview": "深蓝影棚 + @remotion/three 真实 3D 等距节点/传送带/光束粒子 + 景深聚光",
        "layout_grammar": "3D 摄像机环绕推拉 + 数据块物理流转碰撞 + 粗描边高对比悬浮字幕",
        "palette": {
            "bg": "#0B1020",
            "surface": "#131C33",
            "ink": "#F8FAFC",
            "accent": "#38BDF8",
            "accent2": "#A855F7",
        },
        "subtitle_mode": "stroke_dark",
        "bgm_style": "electronic_tech",
        "bpm": 122.0,
        "cover_theme": "dark",
        "keywords": ["3d", "显卡", "3060", "渲染", "算力", "本地", "物理", "模型", "推理", "沙盒", "工厂"],
    },
    "vibe_cinema_9x16": {
        "preset": "vibe_cinema_9x16",
        "name": "电影感 3D/Shader 情绪短片",
        "line": "B",
        "cluster_id": 4,
        "stage_mode": "threejs_3d",
        "worldview": "高反差电影级 3D 光影/Shader 隐喻 + 强音乐重拍卡点 + 极简情绪留白",
        "layout_grammar": "9:16 竖屏三拍起承转合 + 0.3s 抽空重拍落点 + 克制电影金句",
        "palette": {
            "bg": "#05070E",
            "surface": "#0E1424",
            "ink": "#F8FAFC",
            "accent": "#38BDF8",
            "accent2": "#F43F5E",
        },
        "subtitle_mode": "none",
        "bgm_style": "electronic_tech",
        "bpm": 110.0,
        "cover_theme": "dark",
        "keywords": ["情感", "关系", "孤独", "放手", "治愈", "人生", "隐喻", "vibe"],
    },
}

_STAGE_TO_PRESET = {
    "light_bento": "daylight_bento",
    "dark_geek": "noir_terminal",
    "neopop_cards": "editorial_neopop",
    "whiteboard": "infinite_whiteboard",
    "threejs_sandbox": "iso_3d_factory",
    "threejs_3d": "vibe_cinema_9x16",
}


def load_history(history_path: pathlib.Path | None = None) -> list[dict[str, Any]]:
    hp = history_path or DEFAULT_HISTORY
    if not hp.is_file():
        return []
    try:
        data = json.loads(hp.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _entry_preset(entry: dict[str, Any]) -> str:
    if entry.get("style_preset") in STYLE_PACKS:
        return entry["style_preset"]
    return _STAGE_TO_PRESET.get(str(entry.get("stage_mode", "")), "")


def get_style_pack(preset: str) -> dict[str, Any]:
    if preset not in STYLE_PACKS:
        valid = ", ".join(STYLE_PACKS.keys())
        raise ValueError(f"Unknown style preset '{preset}'. Valid presets: {valid}")
    return json.loads(json.dumps(STYLE_PACKS[preset]))


def recommend_styles(
    topic: str,
    line: str = "A",
    history_path: pathlib.Path | None = None,
    top_k: int = 3,
) -> dict[str, Any]:
    """Score style packs by topic affinity minus strong recency collision penalties."""
    line_u = line.upper()
    hist = load_history(history_path)
    recent_5 = hist[-5:]
    recent_presets = [_entry_preset(h) for h in recent_5 if _entry_preset(h)]
    last_preset = recent_presets[-1] if recent_presets else None

    topic_low = topic.lower()
    scored: list[dict[str, Any]] = []
    # Distance penalties: immediate previous episode gets -10.0 hard cooldown
    penalties_by_age = [10.0, 4.5, 2.2, 1.0, 0.5]

    for preset, pack in STYLE_PACKS.items():
        if pack["line"] != line_u:
            continue
        kw_hits = [kw for kw in pack["keywords"] if kw in topic_low]
        affinity = 1.0 + len(kw_hits) * 1.25

        cooldown_penalty = 0.0
        cooldown_reason = "近期未使用（零撞车）"
        for age, past in enumerate(reversed(recent_presets)):
            if past == preset:
                cooldown_penalty = penalties_by_age[min(age, len(penalties_by_age) - 1)]
                cooldown_reason = (
                    "上期刚用过（强冷却避让）" if age == 0 else f"近 {age + 1} 期用过（自动降权）"
                )
                break

        score = round(affinity - cooldown_penalty, 2)
        scored.append(
            {
                "preset": preset,
                "name": pack["name"],
                "score": score,
                "affinity": round(affinity, 2),
                "cooldown_penalty": cooldown_penalty,
                "cooldown_reason": cooldown_reason,
                "matched_keywords": kw_hits,
                "worldview": pack["worldview"],
                "layout_grammar": pack["layout_grammar"],
                "bgm_style": pack["bgm_style"],
                "bpm": pack["bpm"],
                "subtitle_mode": pack["subtitle_mode"],
            }
        )

    scored.sort(key=lambda x: (-x["score"], x["preset"]))
    return {
        "line": line_u,
        "topic": topic,
        "last_used_preset": last_preset,
        "recent_presets": recent_presets,
        "recommended": scored[0]["preset"] if scored else ("noir_terminal" if line_u == "A" else "vibe_cinema_9x16"),
        "candidates": scored[:top_k],
        "all_ranked": scored,
    }


def build_episode_style_block(
    preset: str,
    routing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    pack = get_style_pack(preset)
    block: dict[str, Any] = {
        "preset": pack["preset"],
        "name": pack["name"],
        "cluster_id": pack["cluster_id"],
        "stage_mode": pack["stage_mode"],
        "worldview": pack["worldview"],
        "layout_grammar": pack["layout_grammar"],
        "subtitle_mode": pack["subtitle_mode"],
        "palette": pack["palette"],
        "bgm_style": pack["bgm_style"],
        "bpm": pack["bpm"],
        "cover_theme": pack["cover_theme"],
    }
    if routing:
        block["anti_collision"] = {
            "last_used_preset": routing.get("last_used_preset"),
            "alternatives": [
                {"preset": c["preset"], "name": c["name"], "score": c["score"]}
                for c in routing.get("candidates", [])
            ],
        }
    return block


def record_style_history(
    episode_id: str,
    topic: str,
    preset: str,
    aspect: str = "16:9",
    history_path: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    """Idempotently record or update an episode's style in recipe_history.json."""
    hp = history_path or DEFAULT_HISTORY
    pack = get_style_pack(preset)
    hist = load_history(hp)
    entry = {
        "episode_id": episode_id,
        "topic": topic,
        "style_preset": preset,
        "cluster_id": pack["cluster_id"],
        "stage_mode": pack["stage_mode"],
        "aspect": aspect,
        "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    replaced = False
    for i, item in enumerate(hist):
        if item.get("episode_id") == episode_id:
            hist[i] = entry
            replaced = True
            break
    if not replaced:
        hist.append(entry)
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(json.dumps(hist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return hist


# ---------------------------------------------------------------------------
# Unified V2.0 Style Skins bridge (reads _lib/visual_atoms/skins.json)
# Keeps legacy STYLE_PACKS 100% intact for studio.py callers.
# ---------------------------------------------------------------------------
_SKINS_JSON = HERE / "visual_atoms" / "skins.json"
_CATALOG_JSON = HERE / "visual_atoms" / "catalog.json"


def list_visual_skins() -> dict[str, dict[str, Any]]:
    """Return all 8 unified cross-engine Style Skins shared with Remotion."""
    if not _SKINS_JSON.is_file():
        return {}
    return json.loads(_SKINS_JSON.read_text(encoding="utf-8")).get("skins", {})


def get_visual_skin(skin_id: str) -> dict[str, Any]:
    skins = list_visual_skins()
    if skin_id not in skins:
        raise ValueError(f"Unknown visual skin '{skin_id}'. Valid: {', '.join(skins.keys())}")
    return json.loads(json.dumps(skins[skin_id]))


def recommend_visual_skins(topic: str, top_k: int = 3, lookback: int = 3) -> dict[str, Any]:
    """Recommend cross-species Style Skins avoiding last `lookback` episodes in catalog.json."""
    skins = list_visual_skins()
    recent: list[str] = []
    if _CATALOG_JSON.is_file():
        cat = json.loads(_CATALOG_JSON.read_text(encoding="utf-8"))
        recent = [
            str(h["style_skin"])
            for h in cat.get("recipe_history", [])[-lookback:]
            if h.get("style_skin")
        ]
    topic_low = topic.lower()
    ranked: list[dict[str, Any]] = []
    for sid, sk in skins.items():
        hits = [kw for kw in sk.get("bestFor", []) if any(ch in topic_low for ch in kw.split("/"))]
        penalty = 10.0 if sid in recent else 0.0
        ranked.append(
            {
                "id": sid,
                "name": sk["name"],
                "family": sk["family"],
                "score": round(1.0 + len(hits) * 1.4 - penalty, 2),
                "in_cooldown": sid in recent,
                "vibe": sk["vibe"],
            }
        )
    ranked.sort(key=lambda x: (-x["score"], x["id"]))
    # Prefer distinct families across top_k candidates (true cross-species brainstorm!)
    picked: list[dict[str, Any]] = []
    used_families: set[str] = set()
    for item in ranked:
        if len(picked) >= top_k:
            break
        if item["family"] not in used_families:
            picked.append(item)
            used_families.add(item["family"])
    return {"topic": topic, "recent_cooldown": recent, "recommended": picked, "all_ranked": ranked}


def recommend_explanations(topic: str, top_k: int = 3, recent: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Gate 1 candidates by communicative purpose. Does not pick a surface for a shot."""
    catalog = json.loads((HERE / 'visual_atoms' / 'directions.json').read_text(encoding='utf-8'))
    def score(key: str) -> int:
        return sum(word in topic for word in catalog[key]['keywords'])

    ranked = sorted(catalog, key=lambda key: (key in recent, -score(key)))
    selected: list[dict[str, Any]] = []
    for key in ranked:
        if len(selected) >= top_k:
            break
        candidate = catalog[key]
        if any(prev['family'] == candidate['family'] or prev['layout'] == candidate['layout']
               or prev['text'] == candidate['text'] for prev in selected):
            continue
        selected.append(dict(id=key, **candidate))
    return selected
