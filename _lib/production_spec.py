"""Convert a project edit into local, independently replaceable picture jobs."""
from __future__ import annotations

from copy import deepcopy
from graphlib import TopologicalSorter
import json
import math
from pathlib import Path

from action_board import frame_ranges
from edit_map import compile_edit, normalize_timeline
from generation_plan import compile_plan
from vibe_preview import digest, fingerprint


def local(root, name):
    if not isinstance(name, str) or not name.strip() or Path(name).is_absolute():
        raise ValueError("expected project-relative file")
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"outside project: {name}")
    return path


def read(root, name):
    def unique(pairs):
        result = dict(pairs)
        if len(pairs) != len(result):
            raise ValueError(f"{name}: duplicate JSON key")
        return result
    return json.loads(local(root, name).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def from_edit(doc, aspect, project):
    """A-line DSL, timecoded dialogue, frame cuts and Vibe beats share local clocks."""
    doc = normalize_timeline(doc)
    source = doc.get("shots") or doc.get("cuts") or doc.get("segments")
    if not source and doc.get("beats") and "shot_id" in doc["beats"][0]:
        source = doc["beats"]
    protected = {"keyframe_ref", "video_model", "take_review", "intentional_impact_freeze", "is_still_image"}
    if ("consistency_anchor" in doc or "action_selection_sha256" in doc or "audio_plan" in doc
            or any(isinstance(s.get("action"), dict) or protected.intersection(s)
                   or any(key.startswith("src_") for key in s) for s in source or [])):
        raise ValueError("use board for reference, action or source metadata")
    edit = compile_edit(doc)
    hz = edit["fps"]
    shots = []
    for i, s in enumerate(edit["shots"]):
        visual = {k:v for k,v in (source[i] if source else {}).items()
                  if k not in {"start_s","end_s","start_frame","end_frame","duration_frames","duration_s",
                               "out_t0","out_t1","t","t0","t1","stampT","local_events"}}
        start, count = s["start"], s["end"] - s["start"]
        marks = [dict(e, frame=e["frame"] - start) for e in s["events"]]
        shots.append(dict(shot_id=s["id"], subject_action=s["description"],
                          duration_s=count / hz, duration_frames=count,
                          local_events=marks, visual=visual))
    return dict(project_id=project, fps=hz, aspect_ratio=aspect, shots=shots)


def load(root, name):
    spec = read(root, name)
    if extra := spec.keys() - set("board timeline project_id aspect_ratio backends assets shots "
                                  "limits depends_on post_layers guides".split()):
        raise ValueError(f"unknown production keys: {sorted(extra)}")
    if ("board" in spec) == ("timeline" in spec):
        raise ValueError("provide exactly one of board or timeline")
    if "board" in spec:
        board = read(root, spec["board"])
        if "action_selection_sha256" in board or any(
                any(k.startswith("src_") or k == "take_review" for k in shot) for shot in board["shots"]):
            raise ValueError("use the original board before media selection")
    else:
        board = from_edit(read(root, spec["timeline"]), spec["aspect_ratio"], spec["project_id"])
    if "guides" in spec:
        # Loading an old config against a new rehearsal must not keep the old motion.
        from stage_guides import bind_guides
        expected = dict(assets={}, shots={s["shot_id"]: {} for s in board["shots"]})
        bind_guides(root, board, expected, spec["guides"])
        for sid, item in expected["shots"].items():
            key, = item["refs"]
            if (spec.get("assets", {}).get(key) != expected["assets"][key] or
                    key not in spec.get("shots", {}).get(sid, {}).get("refs", [])):
                raise ValueError(f"{sid}: stale stage guide, initialize from the current board")
    # Quantize absolute boundaries once. Keep the same frame grid through action review and export.
    hz = board.get("fps")
    if type(hz) not in (int, float) or not math.isfinite(hz) or hz <= 0:
        raise ValueError("expected positive fps")
    for i, (start, end) in enumerate(frame_ranges(board)):
        shot = board["shots"][i]
        if not i and start:
            raise ValueError("production board must start at frame zero")
        if shot.get("intentional_impact_freeze") or shot.get("is_still_image") or shot.get("video_model") == "still_cutaway":
            raise ValueError("picture pipeline requires moving sources")
        if "duration_frames" in shot and type(shot["duration_frames"]) is not int:
            raise ValueError("expected integer duration_frames")
        for k in ("t0","t1","out_t0","out_t1"):
            shot.pop(k, None)
        shot.update(duration_s=(end-start)/hz, duration_frames=end-start)
    plan = compile_plan(board, {k: spec.get(k, {}) for k in ("backends","assets","shots")}, root)
    ids = {s["shot_id"] for s in plan["shots"]}
    for key in ("depends_on", "post_layers"):
        if not isinstance(spec.get(key, {}), dict) or spec.get(key, {}).keys() - ids:
            raise ValueError(f"{key}: expected known shot IDs")
    deps = spec.get("depends_on", {})
    for sid, parents in deps.items():
        if (not isinstance(parents, list) or any(p not in ids for p in parents)
                or len(set(parents)) != len(parents)):
            raise ValueError(f"{sid}: expected distinct, known dependencies")
    order = list(TopologicalSorter({s["shot_id"]: deps.get(s["shot_id"], [])
                                    for s in plan["shots"]}).static_order())
    limits = spec.get("limits", {})
    if (not isinstance(limits, dict) or limits.keys() - {"total", "per_shot"}
            or any(type(n) is not int or n < 0 for n in limits.values())):
        raise ValueError("limits: expected nonnegative total and per_shot attempt counts")
    return spec, board, plan, order


def layers(spec, root, sid, length):
    result = []
    rows = spec.get("post_layers", {}).get(sid, [])
    if not isinstance(rows, list):
        raise ValueError(f"{sid}: expected post_layers list")
    for item in rows:
        if not isinstance(item, dict) or item.keys() - {"asset","frame","end_frame_exclusive","x","y"}:
            raise ValueError(f"{sid}: invalid post layer")
        start, stop = item.get("frame"), item.get("end_frame_exclusive")
        if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= length:
            raise ValueError(f"{sid}: post layer outside [0,{length})")
        coords = [item.get(k, .5) for k in ("x","y")]
        if not all(type(n) in (int, float) and math.isfinite(n) and 0 <= n <= 1 for n in coords):
            raise ValueError(f"{sid}: invalid post layer placement")
        asset = spec.get("assets", {}).get(item.get("asset"), {})
        if asset.get("role") != "overlay":
            raise ValueError(f"{sid}: post layer needs a registered overlay")
        path = local(root, asset["file"])
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"{sid}: missing post layer {asset['file']}")
        sha = digest(path)
        if asset.get("sha256", sha) != sha:
            raise ValueError(f"{sid}: post layer digest mismatch")
        result.append(dict(file=asset["file"], sha256=sha, frame=start, end_frame_exclusive=stop,
                           x=coords[0], y=coords[1]))
    return result


REPAIRS = {
    "identity": "换用已确认的角色或物体参考，或调整身份控制",
    "motion": "调整动作分解、运动引导或起止姿势",
    "framing": "调整机位、布局或构图参考，可先用 frame-plan 求解",
    "timing": "调整镜长、动作帧或速度约束",
    "content": "修订画面指令、参考或控制条件",
    "transport": "确认原任务已停止或未送达，再按限额重新领取",
}


def keys(request, model):
    """Hash the local execution inputs separately from their timeline placement.

    Snapshot includes a seed. Reuse and repair keys exclude random draws,
    local names and placement. A failed identity cannot be fixed with a new lens.
    """
    req = deepcopy(request)
    shot = req.pop("shot")
    for k in ("start_frame", "end_frame_exclusive"):
        req.pop(k)
    if req["action"]:
        for k in ("start_frame", "end_frame_exclusive", "index"):
            req["action"].pop(k, None)
        for beat in req["action"]["beats"]:
            beat.pop("output_frame")
    for k in ("out_t0","out_t1","t0","t1","start_frame","end_frame","stampT"):
        shot.pop(k, None)
    # recut records the same shot's position in the preceding edit, not a media trim.
    visual = shot.get("visual")
    origin = visual.get("origin") if isinstance(visual, dict) else None
    if (isinstance(origin, dict) and origin.keys() == {"shot", "start", "end"}
            and origin["shot"] == shot["shot_id"]
            and type(origin["start"]) is int and type(origin["end"]) is int and origin["start"] >= 0
            and origin["end"] - origin["start"] == req["duration_frames"]):
        visual.pop("origin")
    req.update(shot=shot, model=model)
    for field in ("seed", "random_seed", "take"):
        req["controls"].pop(field, None)
    if isinstance(req["prompt"], str):
        req["prompt"] = " ".join(req["prompt"].split())
    for ref in req["references"]:
        ref.pop("file", None)  # Local spelling is not a visual change. Keep ID, role and digest.
    if "capture" in req:
        # The generated instruction embeds the normalized editorial prompt.
        req["capture"]["prompt"] = " ".join(req["capture"]["prompt"].split())
    recipe = fingerprint(req)
    controls = req["controls"]
    engine = [model, req["revision"], [(s, v["sha256"], v["start"], v["stop_exclusive"])
                                      for s, v in sorted(req["upstream"].items())]]
    def signal(roles, names, *extra):
        files = [(ref["role"], ref["sha256"]) for ref in req["references"]
                 if ref["role"] in roles.split()]
        selected = {k: controls[k] for k in names.split() if k in controls}
        return fingerprint([engine, files, selected, extra])
    action = shot.get("action") or {}
    camera = action.get("camera") if isinstance(action, dict) else None
    beats = action.get("beats") if isinstance(action, dict) else None
    timing = [req["duration_frames"], req["fps"], beats, shot.get("local_events")]
    if "capture" in req:
        timing.append([req["capture"]["duration_frames"], req["capture"]["start"]])
    prompt = " ".join((req["prompt"] or "").split()) if isinstance(req["prompt"], str) else ""
    repair = dict(
        identity=signal("character object reference keyframe first source", "identity character_strength"),
        motion=signal("motion pose first last keyframe source", "motion pose trajectory", beats,
                      prompt),
        framing=signal("camera layout first keyframe source", "framing camera layout", camera,
                       shot.get("shot_size"), req["aspect_ratio"]),
        timing=signal("motion first last source", "timing speed motion", timing),
        content=fingerprint([engine, prompt, timing, req["aspect_ratio"],
                             [(r["role"], r["sha256"]) for r in req["references"]],
                             {k:v for k,v in controls.items() if k not in ("seed","random_seed","take")},
                             req["overlays"], camera, shot.get("shot_size")]))
    return recipe, repair
