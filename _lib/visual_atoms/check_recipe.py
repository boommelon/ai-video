#!/usr/bin/env python3
"""Anti-Repetition Guard & Catalog Inspector for `_lib/visual_atoms/` (V2.0)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG_PATH = HERE / "catalog.json"
SKINS_PATH = HERE / "skins.json"


def check_recipe_freshness(
    proposed_atoms: list[str],
    lookback: int = 3,
    proposed_skin: str | None = None,
) -> dict:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    hist = data.get("recipe_history", [])[-lookback:]
    recent_atoms = {a for h in hist for a in h.get("atoms", [])}
    recent_skins = [h.get("style_skin") for h in hist if h.get("style_skin")]
    overlaps = sorted(set(proposed_atoms) & recent_atoms)
    skin_collision = bool(proposed_skin and proposed_skin in recent_skins)
    return {
        "ok": len(overlaps) == 0 and not skin_collision,
        "overlaps": overlaps,
        "skin_collision": skin_collision,
        "recent_skins": recent_skins,
        "checked_against": [h.get("episode") for h in hist],
    }


def list_fresh_skins(lookback: int = 3) -> dict:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    skins = json.loads(SKINS_PATH.read_text(encoding="utf-8"))["skins"]
    recent_skins = {h.get("style_skin") for h in data.get("recipe_history", [])[-lookback:] if h.get("style_skin")}
    return {
        "recent_skins_cooldown": sorted(recent_skins),
        "fresh_skins": [
            {"id": sid, "name": s["name"], "family": s["family"], "bestFor": s["bestFor"]}
            for sid, s in skins.items()
            if sid not in recent_skins
        ],
    }


def check_explanation_choices(choices: list[dict]) -> dict:
    """Compare declared framing, not cosmetics. This is not a pixel classifier.

    Optional overlays describe persistent explanatory elements as role@position.
    Source credits, subtitles and other required accessibility aids are out of scope.
    """
    book = json.loads((HERE / "directions.json").read_text(encoding="utf-8"))
    if not isinstance(choices, list) or len(choices) < 2:
        raise ValueError("at least two alternatives required")
    slots, layouts, groups = {}, {}, {}
    for i, item in enumerate(choices, 1):
        if not isinstance(item, dict):
            raise ValueError(f"choice {i} must be an object")
        key = item.get("direction")
        if key not in book:
            raise ValueError(f"unknown direction {key!r}")
        overlays = item.get("overlays", [])
        if not isinstance(overlays, list) or not all(isinstance(x, str) and "@" in x for x in overlays):
            raise ValueError("overlays must be a list of role@position strings")
        for token in sorted(set(overlays)):
            slots.setdefault(token, []).append(i)
        layouts.setdefault(item.get("layout") or book[key]["layout"], []).append(i)
        groups.setdefault(book[key]["family"], []).append(i)
    repeats = {field: {k: v for k, v in values.items() if len(v) > 1}
               for field, values in (("overlays", slots), ("layouts", layouts), ("families", groups))}
    return {"ok": not any(repeats.values()), "repeated": repeats, "choices": len(choices)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Visual Atoms V2.0 Anti-Repetition Guard")
    parser.add_argument("atoms", nargs="*", help="Proposed atom/skin IDs to check")
    parser.add_argument("--skin", default=None, help="Proposed primary style_skin ID")
    parser.add_argument("--lookback", type=int, default=3, help="Episodes to look back")
    parser.add_argument("--list-skins", action="store_true", help="List all unified style skins")
    parser.add_argument("--fresh", action="store_true", help="List skins NOT used in last N episodes")
    parser.add_argument("--explain", help="Suggest ways of showing a topic before choosing a skin")
    parser.add_argument("--check-choices", type=Path, help="Compare Gate 1 alternatives from a JSON list")
    args = parser.parse_args()
    if args.explain:
        sys.path.insert(0, str(HERE.parent))
        from style_packs import recommend_explanations
        print(json.dumps(recommend_explanations(args.explain), ensure_ascii=False, indent=2))
        return 0
    if args.check_choices:
        try:
            result = check_explanation_choices(json.loads(args.check_choices.read_text(encoding="utf-8")))
        except (ValueError, OSError, TypeError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 2

    if args.list_skins:
        skins = json.loads(SKINS_PATH.read_text(encoding="utf-8"))["skins"]
        print(json.dumps({k: {"name": v["name"], "family": v["family"], "bestFor": v["bestFor"]} for k, v in skins.items()}, ensure_ascii=False, indent=2))
        return 0
    if args.fresh:
        print(json.dumps(list_fresh_skins(lookback=args.lookback), ensure_ascii=False, indent=2))
        return 0

    res = check_recipe_freshness(args.atoms, lookback=args.lookback, proposed_skin=args.skin)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
