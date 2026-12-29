"""Compile local, versioned generation instructions. No account, inference or delivery."""
from __future__ import annotations

from copy import deepcopy
import json
import math
from pathlib import Path
import re

if __package__:
    from .action_board import frame_ranges
    from .capture import plan_capture, validate_handles
    from .shotlist_gate import validate_shotlist
    from .vibe_preview import digest, fingerprint
else:
    from action_board import frame_ranges
    from capture import plan_capture, validate_handles
    from shotlist_gate import validate_shotlist
    from vibe_preview import digest, fingerprint


def _name(s):
    return isinstance(s, str) and bool(s.strip()) and s == s.strip()


def _fields(obj, keys, where):
    if not isinstance(obj, dict) or not all(map(_name, obj)):
        raise ValueError(f"{where}: expected named fields")
    if keys is not None and (extra := obj.keys() - set(keys.split())):
        raise ValueError(f"{where}: unknown fields {sorted(extra)}")
    return obj


def _list(items, where, test=_name, *, empty=True):
    if (not isinstance(items, list) or not empty and not items
            or not all(map(test, items)) or len(set(items)) != len(items)):
        raise ValueError(f"{where}: expected distinct valid values")
    return items


def _positive(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def _ratio(s):
    return _name(s) and bool(re.fullmatch(r"[1-9]\d*:[1-9]\d*", s))


def _check_spec(spec):
    _fields(spec, "backends assets shots", "spec")
    for section in ("backends", "assets", "shots"):
        _fields(spec.get(section, {}), None, section)
    for key, profile in spec.get("backends", {}).items():
        _fields(profile, "revision model controls fps aspects durations_s reference_durations_s "
                "max_refs limits conflicts required max_shots", key)
        if type(profile.get("max_shots", 1)) is not int or profile.get("max_shots", 1) < 1:
            raise ValueError(f"{key}: expected positive integer max_shots")
        if not _name(profile.get("revision")) or not _name(profile.get("model", key)):
            raise ValueError(f"{key}: expected revision and valid model if supplied")
        supported = _list(profile.get("controls"), f"{key}.controls")
        for field in ("fps", "aspects", "durations_s", "reference_durations_s"):
            if field in ("fps", "aspects") or field in profile:
                _list(profile.get(field), f"{key}.{field}", _ratio if field == "aspects" else _positive,
                      empty=False)
        limits = _fields(profile.get("limits", {}), None, f"{key}.limits")
        if any(type(n) is not int or n < 0 for n in [profile.get("max_refs", 0), *limits.values()]):
            raise ValueError(f"{key}: reference limits must be nonnegative integers")
        declared = set(_list(profile.get("required", []), key)) | limits.keys()
        if not isinstance(profile.get("conflicts", []), list):
            raise ValueError(f"{key}: expected conflicts list")
        for pair in profile.get("conflicts", []):
            if len(_list(pair, key)) != 2:
                raise ValueError(f"{key}: each conflict needs two control names")
            declared.update(pair)
        if "durations_s" in profile and not set(profile.get("reference_durations_s", [])) <= set(profile["durations_s"]):
            raise ValueError(f"{key}: reference durations must belong to durations_s")
        if declared - set(supported):
            raise ValueError(f"{key}: constraints on undeclared controls {sorted(declared-set(supported))}")
    for key, asset in spec.get("assets", {}).items():
        if key.startswith("board:"):
            raise ValueError("asset IDs cannot start with board:")
        _fields(asset, "file role identity sha256", key)
        if not all(map(_name, [asset.get("file"), asset.get("role"), asset.get("identity", key)])):
            raise ValueError(f"{key}: expected file, role and a valid identity if supplied")
        if "sha256" in asset and (not _name(asset["sha256"]) or not re.fullmatch("[0-9a-f]{64}", asset["sha256"])):
            raise ValueError(f"{key}: expected lowercase SHA-256")


def _implicit_refs(shot, anchor):
    """A board reference must not disappear merely because the spec omitted it."""
    if "keyframe_ref" in shot:
        yield "keyframe", "keyframe", shot["keyframe_ref"]
    if "subject_sheet" in anchor:
        yield "sheet", "reference", anchor["subject_sheet"]
    images = anchor.get("reference_images", [])
    if isinstance(images, dict):
        images = list(images.values())
    if not isinstance(images, list):
        raise ValueError("consistency_anchor.reference_images must list local files")
    for i, path in enumerate(images):
        yield f"image-{i}", "reference", path
    action = shot.get("action")
    if isinstance(action, dict):
        for role, path in action.get("references", {}).items():
            yield f"action-{role}", "reference", path


def _bind(root, asset, cache, issues):
    name = asset["id"]
    file = asset["file"]
    try:
        if not _name(file) or Path(file).is_absolute():
            raise ValueError
        path = (root / file).resolve()
        if not path.is_relative_to(root) or not path.is_file() or not path.stat().st_size:
            raise ValueError
        if path not in cache:
            cache[path] = digest(path)
    except (OSError, ValueError, RuntimeError):
        issues.append(f"{name} 缺少可用素材 {file}，请补齐项目目录内的非空文件")
        return {**asset, "sha256": None}
    if "sha256" in asset and asset["sha256"] != cache[path]:
        issues.append(f"{name} 素材摘要不符，请恢复已确认版本或重新审核后更新 sha256")
    return {**asset, "sha256": cache[path]}


def check_capabilities(profile, request, issues):
    backend = request["backend"]
    if profile is None:
        issues.append(f"未登记后端 {backend}，请补充能力档案并绑定本镜")
        return
    if profile.get("model") and request["shot"].get("video_model", profile["model"]) != profile["model"]:
        issues.append(f"后端 {backend} 与 video_model 不符，请核对机型")
    for field, supported in (("fps", "fps"), ("aspect_ratio", "aspects")):
        if request[field] not in profile[supported]:
            issues.append(f"{field} 不匹配，请选支持 {request[field]} 的后端，现有 {profile[supported]}")
    refs = request["references"]
    roles = [ref["role"] for ref in refs]
    needs = set(roles) | request["controls"].keys()
    if request["overlays"]:
        needs.add("overlay")
    for key in sorted(needs - set(profile["controls"])):
        issues.append(f"后端 {backend} 不支持 {key}，请更换后端或拆出独立的 {key} 工序")
    for key in sorted(set(profile.get("required", [])) - needs):
        issues.append(f"后端 {backend} 还需要 {key}，请补充对应输入")
    for a, b in profile.get("conflicts", []):
        if {a, b} <= needs:
            issues.append(f"{a} 和 {b} 不能同时使用，请分两步制作或更换后端")
    if len(refs) > profile.get("max_refs", len(refs)):
        issues.append(f"共 {len(refs)} 份输入，超过上限 {profile['max_refs']}，请拆分镜头或分层")
    for key in sorted(set(roles)):
        limit = profile.get("limits", {}).get(key, 1 if key in ("first", "last") else len(roles))
        if roles.count(key) > limit:
            issues.append(f"{key} 超过上限 {limit}，请拆分或更换后端")
    durations = profile.get("durations_s")
    if any(k in roles for k in ("character", "environment", "reference", "style", "object")):
        durations = profile.get("reference_durations_s", durations)
    return durations


def _check_backend(profile, request, issues, need):
    durations = check_capabilities(profile, request, issues)
    if profile is None:
        return
    if "handles" in need:
        plan_capture(request, need["handles"], durations, issues)
    elif durations and not any(abs(d*request["fps"]-request["duration_frames"]) < 1e-6 for d in durations):
        sec = request["duration_s"]
        longest = max(durations)
        repair = (f"按最多 {longest} 秒拆成至少 {math.ceil(sec/longest)} 镜，逐镜核对余量和接点"
                  if sec > longest else f"可先制 {min(d for d in durations if d>=sec)} 秒再人工确认裁点和尾姿")
        issues.append(f"时长 {sec:g} 秒不支持，可选 {sorted(durations)} 秒。{repair}，不得补末帧")


def _references(shot, anchor, need, assets, frames, root, cache, identities, issues):
    sid = shot["shot_id"]
    refs = []
    overlays = need.get("overlays", [])
    if not isinstance(overlays, list):
        raise ValueError(f"{sid}: expected overlays list")
    selected = list(_list(need.get("refs", []), f"{sid}.refs"))
    for layer in overlays:
        _fields(layer, "asset frame end_frame_exclusive x y", f"{sid}.overlay")
        a, b = layer.get("frame"), layer.get("end_frame_exclusive")
        key = layer.get("asset")
        if type(a) is not int or type(b) is not int or not 0 <= a < b <= frames:
            issues.append(f"叠层 {key} 越界，请使用镜内帧 [0,{frames})")
        if any(type(layer.get(k)) not in (int, float) or not 0 <= layer[k] <= 1 for k in ("x", "y")):
            issues.append(f"叠层 {key} 的 x、y 应为归一化坐标")
        if not _name(key) or assets.get(key, {}).get("role") != "overlay":
            issues.append(f"叠层 {key} 缺少 role=overlay 素材")
        elif key not in selected:
            selected.append(key)
    for key in selected:
        if key not in assets:
            issues.append(f"未登记素材 {key}，请在 assets 补充角色和文件")
            continue
        refs.append({"id": key, **assets[key]})
    # Legacy boards also allow a description (e.g. "previous exit pose").
    # An asset keyed by that description resolves it without rewriting the board.
    for key, role, path in _implicit_refs(shot, anchor):
        if not _name(path):
            raise ValueError(f"{sid}: invalid reference {key}")
        suitable = {"keyframe", "first"} if role == "keyframe" else None
        if path in assets:
            if suitable and assets[path]["role"] not in suitable:
                issues.append(f"{key} 请绑定 keyframe 或 first 素材")
            if not any(r["id"] == path for r in refs):
                refs.append(dict(id=path, **assets[path]))
        elif not any(r["file"] == path and (not suitable or r["role"] in suitable) for r in refs):
            refs.append(dict(id=f"board:{key}", role=role, file=path))
    bound = []
    for ref in refs:
        item = _bind(root, ref, cache, issues)
        identity = item.get("identity")
        if item["role"] == "overlay" and not any(x.get("asset") == item["id"] for x in overlays):
            issues.append(f"叠层 {item['id']} 缺少准确起止帧，请填写 overlays")
        if identity and item["sha256"]:
            old, sha = identities.setdefault(identity, (sid, item["sha256"]))
            if sha != item["sha256"]:
                issues.append(f"{identity} 身份参考与 {old} 不同，请复用已确认文件，换造型请分配新身份")
        bound.append(item)
    return bound, overlays


def compile_plan(board: dict, spec: dict, root: Path) -> dict:
    """Malformed documents raise. A valid but unproducible shot gets actionable issues."""
    json.dumps([board, spec], allow_nan=False)
    _check_spec(spec)
    if not isinstance(board, dict):
        raise ValueError("expected shotlist object")
    report = validate_shotlist(board)
    if not report["ok"]:
        raise ValueError("\n".join(report["errors"]))
    if not _positive(board.get("fps")) or not _ratio(board["aspect_ratio"]):
        raise ValueError("expected positive fps and width:height")
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("expected an existing project root")
    assets, choices = spec.get("assets", {}), spec.get("shots", {})
    ids = [s.get("shot_id") for s in board["shots"]]
    _list(ids, "shot_id")
    if extra := choices.keys() - set(ids):
        raise ValueError(f"unknown shot IDs: {sorted(extra)}")
    anchor = _fields(board.get("consistency_anchor", {}), None, "consistency_anchor")
    actions = {a["shot_id"]: a for a in report.get("action_board", {}).get("shots", [])}
    if __package__:
        from .edit_map import project_events
    else:
        from edit_map import project_events
    cache, identities, results = {}, {}, []
    for sid, start, stop, shot, events in project_events(board, board["fps"], list(frame_ranges(board))):
        if events:  # Preserve the exact request for legacy boards without marks.
            shot = dict(shot, local_events=events)
        need = _fields(choices.get(sid, {}), "backend refs controls overlays prompt handles", sid)
        if "handles" in need:
            validate_handles(need["handles"])
        backend = need.get("backend", "")
        if "backend" in need and not _name(backend):
            raise ValueError(f"{sid}: invalid backend")
        profile = spec.get("backends", {}).get(backend)
        controls = _fields(need.get("controls", {}), None, f"{sid}.controls")
        issues = []
        for key, value in controls.items():
            if key in ("character", "source", "first", "last", "overlay", "reference", "keyframe"):
                issues.append(f"{key} 必须通过 refs 或 overlays 提供可核对的素材")
            if value is None or value == [] or value == {} or (isinstance(value, str) and not value.strip()):
                issues.append(f"请填写 {key} 的实际约束")
        bound, overlays = _references(shot, anchor, need, assets, stop-start, root, cache, identities, issues)
        action = actions.get(sid)
        prompt = need.get("prompt", action["prompt"] if action else shot.get("subject_action") or shot.get("action"))
        if not isinstance(prompt, str) or not prompt.strip():
            issues.append("请补充本镜 prompt 或 subject_action")
        request = dict(backend=backend, revision=(profile or {}).get("revision"), shot_id=sid,
                       fps=board["fps"], aspect_ratio=board["aspect_ratio"], start_frame=start,
                       end_frame_exclusive=stop, duration_frames=stop-start, duration_s=(stop-start)/board["fps"],
                       references=bound, prompt=prompt, controls=controls, overlays=overlays,
                       action=action, consistency_anchor=anchor, shot=shot)
        _check_backend(profile, request, issues, need)
        recipe_id = fingerprint({"version": 1, "request": request, "profile": profile, "needs": need})
        results.append(dict(shot_id=sid, recipe_id=recipe_id, ready=not issues, issues=issues, request=request))
    return deepcopy(dict(project_id=board["project_id"], shots=results, ready=all(s["ready"] for s in results),
                         issues=[f"{s['shot_id']}: {msg}" for s in results for msg in s["issues"]],
                         warnings=report["warnings"]))
