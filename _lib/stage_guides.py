"""Shot-local motion references from the selected camera and exposed drawings."""
from __future__ import annotations

from itertools import groupby
import json
from math import dist
from pathlib import Path

if __package__:
    from . import stage_camera, stage_render
    from .action_board import frame_ranges
    from .stage_cli import local
    from .stage_pose import HAND, actor_order
    from .vibe_preview import digest, encoded, fingerprint
else:
    import stage_camera, stage_render
    from action_board import frame_ranges
    from stage_cli import local
    from stage_pose import HAND, actor_order
    from vibe_preview import digest, encoded, fingerprint


def _point(guide, xyz):
    w, h = guide["width"], guide["height"]
    try:
        u, v, depth = stage_camera.project(xyz, guide["camera"], w/h)
    except ValueError:  # Unguarded joint on the eye plane.
        return dict(xyz_m=xyz, xy_px=None, depth_m=0, in_frame=False)
    return dict(xyz_m=xyz, xy_px=[u*w, v*h] if depth > 0 else None, depth_m=depth,
                in_frame=depth > 0 and 0 <= u < 1 and 0 <= v < 1)


def _drawing(bundle, guide, bodies, source):
    row = bundle["frames"][source]
    points = {key: _point(guide, p) for key, p in row.items()}
    for key, p in points.items():
        if p["in_frame"] and bodies:
            p["blocked_by"] = stage_camera.blocker(guide["camera"]["eye"], row, key, bodies)
    props, interactions = {}, {}
    for event, report in zip(bundle["events"], bundle["report"]["contacts"], strict=True):
        a, b = event["a"], event["b"]
        start, end = event["start"], event["end"]
        active = start <= source < end
        if event["kind"] == "handoff":
            transfer = event.get("transfer", end)
            owner = b if transfer is not None and source >= transfer else a
            props["prop."+event["id"]] = dict(width_m=event["width"], attached_to=owner,
                                               grips=[a, b] if active else [owner])
        if active:
            radii = sum(HAND * guide["actors"][k.split(".")[0]]["size"] for k in (a,b))
            sample = report["samples"][source-start]
            item = interactions[event["id"]] = dict(hand_gap_m=dist(row[a], row[b])-radii)
            if "point" in sample:  # Shared surface, or the object centre for a handoff.
                item.update(target=_point(guide, sample["point"]), residual_m=sample["after_m"])
    result = dict(points=points, props=props, interactions=interactions)
    if witness := bundle.get("witness"):
        strip = witness["frames"][source]
        result["witness"] = dict(top=_point(guide, strip["top"]), width_m=witness["width"],
                                 touching=strip["touching"], angle=strip["angle"])
    return result


def _guide(bundle, shot, sid, bodies):
    start, end = shot["start"], shot["end"]
    exposure = [f-start for f in bundle["exposure"][start:end]]
    events = []
    for event, report in zip(bundle["events"], bundle["report"]["contacts"], strict=True):
        if start <= event["start"] < end:  # Stage pins the entire interaction to one camera.
            events.append(dict(id=event["id"], kind=event["kind"], a=event["a"], b=event["b"],
                               start=event["start"]-start, end=event["end"]-start,
                               normal=report["normal"]))
            if "transfer" in event:
                events[-1]["transfer"] = None if event["transfer"] is None else event["transfer"]-start
    guide = dict(schema="stage-motion/1", shot_id=sid, timebase="shot_local", fps=bundle["fps"],
                 width=bundle["width"], height=bundle["height"], camera=shot["camera"],
                 camera_name=shot["name"], actors=bundle["actors"], actor_order=actor_order(bundle),
                 duration_frames=end-start, exposure=exposure, events=events, drawings=[])
    for frame, held in groupby(exposure):
        drawing = _drawing(bundle, guide, bodies, start+frame)
        guide["drawings"].append(dict(frame=frame, hold=sum(1 for _ in held), **drawing))
    return guide


def _manifest(board, folder, kind):
    """Derive filenames from stage ordinals only, never open a path supplied by a manifest."""
    rows = []
    for i, (shot, (start, end)) in enumerate(zip(board["shots"], frame_ranges(board), strict=True), 1):
        sid = f"S{i:02}"
        if (shot["shot_id"], shot["start_frame"], shot["end_frame"]) != (sid, start, end):
            raise ValueError(f"{sid}: inconsistent stage cut")
        name = f"guides/{sid}.{kind}"
        path = local(folder, name)
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"{sid}: missing motion guide")
        rows.append(dict(shot_id=sid, start_frame=start, end_frame_exclusive=end,
                         file=name, sha256=digest(path)))
    return dict(schema="stage-guides/1", format=kind, board_sha256=fingerprint(board), shots=rows)


def export_guides(folder, bundle, board, bodies, *, video=False):
    """Called inside stage's atomic directory export, before writing the board."""
    if __package__:
        from .stage_guide_view import sheet, movie
    else:
        from stage_guide_view import sheet, movie

    target = folder/"guides"
    target.mkdir()
    for i, shot in enumerate(bundle["shots"], 1):
        sid = f"S{i:02}"
        guide = _guide(bundle, shot, sid, bodies)
        if "acting" in board["shots"][i-1]:
            guide["acting"] = board["shots"][i-1]["acting"]
        stage_render.save_json(target/f"{sid}.json", guide)
        sheet(guide, target/f"{sid}.svg", shot["start"])
        if video:
            movie(guide, target/f"{sid}.mp4", digest(target/f"{sid}.json"))
    names = dict(json="guides.json")
    if video:
        names["mp4"] = "guides-video.json"
    pins = {}
    for kind, name in names.items():
        (folder/name).write_bytes(encoded(_manifest(board, folder, kind)))
        pins[kind] = digest(folder/name)
    # Keep whole-edit pins outside the per-shot requests and their reuse keys.
    board["stage_guides"] = pins
    return names


def _guide_assets(root, board, manifest_name, *, inspect_assets):
    """Pin the full board, but let normal production verify files independently."""
    root = Path(root).resolve()
    if not manifest_name or Path(manifest_name).is_absolute():
        raise ValueError("expected project-relative guide manifest")
    path = local(root, manifest_name)
    plan = board.copy()
    pins = plan.pop("stage_guides", {})
    if not path.is_file() or not isinstance(pins, dict):
        raise ValueError("expected a stage guide manifest and board")
    sha = digest(path)
    kind = next((k for k in ("json", "mp4") if pins.get(k) == sha), None)
    if not kind:
        raise ValueError("guide manifest does not match this stage board")
    expected = (_manifest(plan, path.parent, kind) if inspect_assets else
                json.loads(path.read_bytes()))
    if fingerprint(expected) != sha or expected["board_sha256"] != fingerprint(plan):
        raise ValueError("guide board, cut or asset digest mismatch")
    assets = {}
    for i, item in enumerate(expected["shots"], 1):
        sid = item["shot_id"]
        if sid != f"S{i:02}" or item["file"] != f"guides/{sid}.{kind}":
            raise ValueError("unexpected guide file")
        name = (path.parent/item["file"]).relative_to(root).as_posix()
        assets[sid] = dict(file=name, role="motion", sha256=item["sha256"])
    if not assets or set(assets) != {s["shot_id"] for s in plan["shots"]}:
        raise ValueError("guide shot IDs differ from production shots")
    return assets


def validate_bindings(root, board, spec):
    for sid, asset in _guide_assets(root, board, spec["guides"], inspect_assets=False).items():
        key = f"motion-{sid}"
        if (spec.get("assets", {}).get(key) != asset
                or key not in spec.get("shots", {}).get(sid, {}).get("refs", [])):
            raise ValueError(f"{sid}: stale stage guide, initialize from the current board")


def bind_guides(root, board, spec, manifest_name):
    """Verify all assets before appending one motion ref per shot."""
    guides = _guide_assets(root, board, manifest_name, inspect_assets=True)
    shots = spec["shots"]
    if set(shots) != set(guides):
        raise ValueError("guide shot IDs differ from production shots")
    refs = {}
    for sid in guides:
        key = f"motion-{sid}"
        if key in spec["assets"] or key in shots[sid].get("refs", []):
            raise ValueError(f"already bound: {key}")
        refs[sid] = [*shots[sid].get("refs", []), key]
    spec["guides"] = manifest_name
    for sid, selected in refs.items():
        spec["assets"][f"motion-{sid}"] = guides[sid]
        shots[sid]["refs"] = selected
