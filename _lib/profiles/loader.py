"""Pluggable Genre Profile loader & validator for V4 video architecture."""
from __future__ import annotations

import json
import pathlib
import re
from typing import Any

PROFILES_DIR = pathlib.Path(__file__).resolve().parent
LEGACY_PROFILES = {"auto", "a_line_16x9", "b_line_9x16", "tier1_only"}
REQUIRED_TOP_KEYS = (
    "schema_version",
    "id",
    "name",
    "aspect",
    "palette_90_8_2",
    "pacing",
    "safety_redlines",
    "narrative",
    "metaphor_whitelist",
)


def list_profiles() -> list[str]:
    """Return all registered JSON genre profile names under _lib/profiles/."""
    return sorted(p.stem for p in PROFILES_DIR.glob("*.json") if p.is_file())


def is_legacy_profile(name: str) -> bool:
    return name in LEGACY_PROFILES


def resolve_profile_path(name_or_path: str) -> pathlib.Path | None:
    """Resolve a genre profile name (e.g. 'vox_cxy') or explicit JSON file path."""
    if not name_or_path or is_legacy_profile(name_or_path):
        return None
    direct = pathlib.Path(name_or_path).expanduser()
    if direct.is_file():
        return direct
    candidate = PROFILES_DIR / f"{name_or_path}.json"
    if candidate.is_file():
        return candidate
    return None


def validate_profile(cfg: dict[str, Any]) -> list[str]:
    """Validate structural integrity and regex compilability of a genre profile."""
    errors: list[str] = []
    for k in REQUIRED_TOP_KEYS:
        if k not in cfg:
            errors.append(f"missing required key: {k}")
    pacing = cfg.get("pacing") or {}
    for rng_key in ("cuts_per_min", "v_static_ratio", "first_cut_t_s"):
        val = pacing.get(rng_key)
        if not (isinstance(val, list) and len(val) == 2 and val[0] <= val[1]):
            errors.append(f"pacing.{rng_key} must be a [min, max] pair")
    cats = ((cfg.get("narrative") or {}).get("forbidden_categories")) or []
    for cat in cats:
        pat = cat.get("regex")
        if pat:
            try:
                re.compile(pat)
            except re.error as exc:
                errors.append(f"invalid regex in {cat.get('id')}: {exc}")
    wl = cfg.get("metaphor_whitelist")
    if not isinstance(wl, list) or not wl:
        errors.append("metaphor_whitelist must be a non-empty list")
    return errors


def load_profile(name_or_path: str) -> dict[str, Any]:
    """Load and validate a JSON genre profile by name or path."""
    p = resolve_profile_path(name_or_path)
    if p is None:
        avail = ", ".join(list_profiles()) or "(none)"
        raise FileNotFoundError(
            f"Genre profile '{name_or_path}' not found. Available profiles: {avail}"
        )
    cfg = json.loads(p.read_text(encoding="utf-8"))
    errs = validate_profile(cfg)
    if errs:
        raise ValueError(f"Invalid genre profile '{p}': " + "; ".join(errs))
    cfg["_path"] = str(p)
    return cfg
