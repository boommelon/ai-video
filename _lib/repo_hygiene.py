#!/usr/bin/env python3
"""Anti-Accretion & Context-Budget Ratchet (_lib/repo_hygiene.py · V6).

Prevents documentation bloat, duplicate entry files, and aesthetic-anchor
pollution from creeping back into the boot context of future agent sessions.

Usage:
  python _lib/repo_hygiene.py
  python _lib/repo_hygiene.py --strict   # exit 2 if any hard budget fails
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent

# Guard the union of entry documents, not a claim about a model's token usage.
POINTERS = ("GEMINI.md", "CLAUDE.md", "MASTER_DIRECTOR_SOP.md")
BUDGETS = {
    "AGENTS.md": {"max_lines": 45, "max_bytes": 3200},
    **{name: {"max_lines": 6, "max_bytes": 400} for name in POINTERS},
    "制作进度.md": {"max_lines": 50, "max_bytes": 4500},
    "docs/CREATIVE_PROTOCOLS.md": {"max_lines": 45, "max_bytes": 3200},
    "b-vibe/README.md": {"max_lines": 45, "max_bytes": 3200},
}
TOTAL_BOOT_MAX_BYTES = 8000
MAX_ROOT_SOP_FILES = 1  # Only the thin MASTER_DIRECTOR_SOP.md stub

# Tokens that silently anchor fresh creative sessions into old visual styles or score-gaming
BOOT_POISON_PATTERNS = [
    (r"Persona\s*5", "style anchor 'Persona 5'"),
    (r"酸爵士", "style anchor '酸爵士'"),
    (r"波普漫画", "style anchor '波普漫画'"),
    (r"Risograph", "style anchor 'Risograph'"),
    (r"克莱因蓝", "style anchor '克莱因蓝'"),
    (r"WallAndGap", "pre-baked component anchor 'WallAndGap'"),
    (r"ExpressiveActor", "pre-baked component anchor 'ExpressiveActor'"),
    (r"LeverageScale", "pre-baked component anchor 'LeverageScale'"),
    (r"ECG\s*100", "score-gaming anchor 'ECG 100'"),
    (r"9\.20?\s*分", "score-gaming anchor '9.2分'"),
    (r"champions\.json", "legacy champion registry anchor 'champions.json'"),
    (r"2[–-]4\s*s.*拆", "rigid pacing dogma '2-4s split'"),
]


def check_repo_hygiene(root: pathlib.Path = ROOT, *, handoff_dir: pathlib.Path | None = None,
                       include_legacy: bool = True) -> dict[str, Any]:
    root = root.resolve()
    errors: list[str] = []
    warnings: list[str] = []
    boot_stats: dict[str, dict[str, int]] = {}
    total_boot_bytes = 0

    limits = BUDGETS.copy()
    entry_text = None
    if root.parent.name == "work" and (root.parent.parent / "AGENTS.md").is_file():
        limits["../../AGENTS.md"] = BUDGETS["AGENTS.md"]
    for rel, lim in limits.items():
        fp = root / rel
        if not fp.is_file():
            errors.append(f"missing boot file: {rel}")
            continue
        try:
            raw = fp.read_bytes()
            text = raw.decode("utf-8-sig")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{rel}: {exc}")
            continue
        n_bytes = len(raw)
        n_lines = len(text.splitlines())
        total_boot_bytes += n_bytes
        boot_stats[rel] = {"lines": n_lines, "bytes": n_bytes}
        if not text.strip():
            errors.append(f"empty boot file: {rel}")
        if rel == "AGENTS.md":
            entry_text = text.strip()
            if "docs/CREATIVE_PROTOCOLS.md" not in text:
                errors.append("AGENTS.md: missing new-topic link to docs/CREATIVE_PROTOCOLS.md")
        if rel in POINTERS and text.strip() != "[AGENTS.md](AGENTS.md)":
            problem = " duplicates AGENTS.md" if text.strip() == entry_text else ""
            errors.append(f"{rel}{problem}: keep only [AGENTS.md](AGENTS.md)")

        if n_lines > lim["max_lines"]:
            errors.append(f"{rel}: {n_lines} lines > budget {lim['max_lines']} (archive old content to history/ or docs/)")
        if n_bytes > lim["max_bytes"]:
            errors.append(f"{rel}: {n_bytes} bytes > budget {lim['max_bytes']}")

        for pat, desc in BOOT_POISON_PATTERNS:
            if re.search(pat, text, re.IGNORECASE):
                errors.append(f"{rel}: boot context contains forbidden {desc}")

    if total_boot_bytes > TOTAL_BOOT_MAX_BYTES:
        errors.append(f"total boot context {total_boot_bytes} bytes > budget {TOTAL_BOOT_MAX_BYTES}")

    # Root SOP sprawl check
    root_sops = sorted(p.name for p in root.glob("*") if p.is_file() and "sop" in p.stem.lower() and p.suffix.lower() == ".md")
    if len(root_sops) > MAX_ROOT_SOP_FILES:
        errors.append(f"root SOP sprawl detected ({len(root_sops)} files): {root_sops} — archive old ones to archive_sops/")

    # Compare copies fetched from the PC only on request. No SSH side effect on init.
    if handoff_dir is not None:
        try:
            pointer = (handoff_dir / "ai-video-handoff.md").read_text(encoding="utf-8-sig").strip()
            if pointer != r"E:\tools\ai-video-b-handoff.md":
                errors.append("ai-video-handoff.md: unexpected Windows pointer")
            win = (handoff_dir / "ai-video-b-handoff.md").read_text(encoding="utf-8-sig")
            if win != (root / "b-vibe/README.md").read_text(encoding="utf-8-sig"):
                errors.append("ai-video-b-handoff.md: differs from b-vibe/README.md")
        except (OSError, UnicodeError) as exc:
            errors.append(f"Windows handoff: {exc}")

    # Component sprawl radar (advisory warning, not hard block)
    src_dir = root / "_lib" / "src"
    src_info = {"files": 0, "kb": 0.0}
    if include_legacy and src_dir.is_dir():
        files = [f for f in src_dir.iterdir() if f.is_file()]
        src_bytes = sum(f.stat().st_size for f in files)
        src_info = {"files": len(files), "kb": round(src_bytes / 1024.0, 1)}
        if len(files) > 30:
            warnings.append(
                f"_lib/src/ has {len(files)} files ({src_info['kb']} KB) — advisory: treat pre-baked stages as legacy, prefer core rigs only"
            )

    # Divergent history radar (advisory warning)
    h1 = root / "recipe_history.json"
    h2 = root / "_lib" / "visual_atoms" / "catalog.json"
    if include_legacy and h1.is_file() and h2.is_file():
        try:
            d1 = json.loads(h1.read_text(encoding="utf-8"))
            d2 = json.loads(h2.read_text(encoding="utf-8")).get("recipe_history", [])
            if isinstance(d1, list) and isinstance(d2, list) and len(d1) and len(d2):
                last1 = str(d1[-1].get("episode_id") or "")
                last2 = str(d2[-1].get("episode") or "")
                if last1 != last2:
                    warnings.append(
                        f"legacy history files diverged (recipe_history.json last='{last1}' vs catalog.json last='{last2}') — neither is read in Gate 1 clean-room mode"
                    )
        except Exception:
            warnings.append("could not parse legacy history files for divergence check")

    return {
        "ok": len(errors) == 0,
        "total_boot_bytes": total_boot_bytes,
        "total_boot_budget_bytes": TOTAL_BOOT_MAX_BYTES,
        "boot_files": boot_stats,
        "windows_handoff_checked": handoff_dir is not None,
        "root_sops": root_sops,
        "lib_src": src_info,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="ai-video V6 Anti-Accretion & Context-Budget Ratchet")
    ap.add_argument("--strict", action="store_true", help="Exit 2 when any hard budget or poison check fails")
    ap.add_argument("--root", default=str(ROOT), help="Override project root (for unit tests)")
    ap.add_argument("--handoff-dir", type=pathlib.Path, help="Directory with copies of both Windows handoff files")
    args = ap.parse_args()
    rep = check_repo_hygiene(pathlib.Path(args.root), handoff_dir=args.handoff_dir)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if args.strict and not rep["ok"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
