"""Resolve cover choices against the display edit without loading a media stack."""
from __future__ import annotations

import re
from pathlib import Path

from edit_map import compile_edit, normalize_timeline
from production_spec import read


_FIELDS = {"theme", "headline", "badge", "subline", "accent", "assets", "pick", "crop"}


def badge_ink(accent):
    """Choose the higher contrast of black and white using relative sRGB luminance."""
    if not isinstance(accent, str) or not re.fullmatch(r"#(?:[a-fA-F0-9]{3}|[a-fA-F0-9]{6})", accent):
        raise ValueError("expected a hex accent color")
    rgb = "".join(c*2 for c in accent[1:]) if len(accent) == 4 else accent[1:]
    channels = [c / 255 for c in bytes.fromhex(rgb)]
    linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
    light = sum(c*w for c, w in zip(linear, (.2126, .7152, .0722)))
    return "#000" if (light + .05) / .05 >= 1.05 / (light + .05) else "#fff"


def variants(cover, platforms):
    """A different anchor replaces the whole choice. A window alone refines it."""
    overrides = cover.get("variants", {})
    if not isinstance(overrides, dict) or overrides.keys() - platforms.keys():
        raise ValueError("cover.variants must name active platforms")
    base = {k: v for k, v in cover.items() if k in _FIELDS}
    for name in platforms:
        patch = overrides.get(name, {})
        if not isinstance(patch, dict) or patch.keys() - _FIELDS:
            raise ValueError(f"{name}: unknown cover variant fields")
        cfg = base | patch
        if "pick" in patch and patch["pick"] is None and "crop" not in patch:
            cfg.pop("crop", None)
        if isinstance(patch.get("pick"), dict) and patch["pick"].keys() == {"window"}:
            if not isinstance(base.get("pick"), dict):
                raise ValueError(f"{name}: window needs a shared pick")
            cfg["pick"] = base["pick"] | patch["pick"]
        for field in ("badge", "headline", "subline", "theme"):
            if field in cfg and not isinstance(cfg[field], str):
                raise ValueError(f"{name}: expected text for {field}")
        if "accent" in cfg:
            badge_ink(cfg["accent"])
        if cfg.get("theme", "daylight") not in {"daylight", "dark", "noir_terminal", "whiteboard", "neopop"}:
            raise ValueError(f"{name}: unknown cover theme {cfg['theme']!r}")
        assets = cfg.get("assets", [])
        if not isinstance(assets, list) or not all(isinstance(s, str) and s.strip() for s in assets):
            raise ValueError(f"{name}: expected an array of asset paths")
        if cfg.get("pick") is not None and len(assets) > 1:
            raise ValueError(f"{name}: use at most one companion asset with a frame")
        if "crop" in cfg:
            box = cfg["crop"]
            if (cfg.get("pick") is None or not isinstance(box, list) or len(box) != 4
                    or not all(type(v) in (float, int) for v in box)
                    or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1)):
                raise ValueError(f"{name}: expected a frame crop [left, top, right, bottom] inside 0..1")
        yield name, cfg


def select(edit, pick, previous=None):
    """Window endpoints are inclusive offsets. Never borrow from an adjacent shot."""
    if not isinstance(pick, dict) or pick.keys() - {"shot", "event", "window"}:
        raise ValueError("expected cover pick with shot, event or both and optional window")
    if not pick.keys() & {"shot", "event"} or any(
            not isinstance(pick[k], str) or not pick[k].strip() for k in pick.keys() & {"shot", "event"}):
        raise ValueError("cover pick needs a named shot or event")
    sid, event = pick.get("shot"), pick.get("event")
    shots = [s for s in edit["shots"] if sid is None or s["id"] == sid]
    if not shots:
        raise ValueError(f"missing cover shot {sid!r}")
    if event:
        matches = [(s, e["frame"]) for s in shots for e in s["events"] if e["name"] == event]
        if len(matches) != 1:
            raise ValueError(f"expected one event {event!r} in {sid or 'edit'}, found {len(matches)}")
        shot, anchor = matches[0]
        if not sid and previous and previous.get("event") == event and previous.get("shot") != shot["id"]:
            raise ValueError(f"event {event!r} changed shots, specify shot explicitly")
    else:
        shot = shots[0]
        anchor = shot["start"]
    default = [0, 0] if event else [0, shot["end"] - anchor - 1]
    window = pick.get("window", default)
    if (not isinstance(window, list) or len(window) != 2
            or any(type(n) is not int for n in window) or window[0] > window[1]):
        raise ValueError("cover window needs two ordered integer frame offsets")
    first = max(shot["start"], anchor + window[0])
    last = min(shot["end"] - 1, anchor + window[1])
    if first > last:
        raise ValueError(f"cover window {window} at F{anchor} misses shot {shot['id']!r}")
    return dict(shot=shot["id"], event=event, anchor=anchor, first=first, last=last,
                frame=(first + last) // 2)


def choices(root, episode, targets, previous):
    cover = episode.get("cover") or {}
    configs = dict(variants(cover, targets))
    picks = {k: cfg["pick"] for k, cfg in configs.items() if cfg.get("pick") is not None}
    if not picks:
        return configs, {}, {}
    name = cover.get("timeline", "src/timeline.json")
    doc = read(root, name)
    try:
        edit = compile_edit(doc, fps=episode.get("fps"))
    except (TypeError, KeyError, AttributeError, OverflowError) as exc:
        raise ValueError(f"invalid cover timeline {name}: {exc}") from exc
    # Ordinal fallback IDs from edit-map cannot track inserts or deletions.
    normal = normalize_timeline(doc)
    rows = normal.get("shots") or normal.get("cuts") or normal.get("segments") or []
    if not rows and normal.get("beats") and "shot_id" in normal["beats"][0]:
        rows = normal["beats"]
    named = {r.get("shot_id", r.get("id")) for r in rows}
    selected = {}
    for platform, pick in picks.items():
        try:
            choice = select(edit, pick, previous.get(platform))
            if choice["shot"] not in named and (rows or not choice["event"]):
                raise ValueError("give this shot a stable id before selecting a cover")
            selected[platform] = choice
        except ValueError as exc:
            raise ValueError(f"{platform}: {exc}") from exc
    clock = {k: edit[k] for k in ("frames", "fps", "timeline_sha256")}
    clock["timeline"] = name
    return configs, selected, clock


def extract(movie: Path, source, frames, folder):
    """Validate decoded presentation order and sample each distinct ordinal once."""
    from action_select_media import extract_samples, inspect_video

    fps = source["fps"]
    count, _ = inspect_video(movie, fps, size=source["size"])
    if count != source["frames"]:
        raise ValueError(f"timeline requires {source['frames']} frames, decoded {count}")
    targets = sorted(set(frames))
    paths, _ = extract_samples(movie, folder, targets, fps=fps)
    return dict(zip(targets, paths, strict=True))


def crop_bytes(path, box):
    from io import BytesIO
    from PIL import Image

    with Image.open(path) as image:
        rect = [round(v * d) for v, d in zip(box, image.size * 2)]
        if rect[0] >= rect[2] or rect[1] >= rect[3]:
            raise ValueError("cover crop is smaller than a pixel")
        result = BytesIO()
        image.crop(rect).save(result, format="PNG")
        return result.getvalue()
