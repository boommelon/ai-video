"""Make an editable offline cut from a promoted, owner-reviewed Vibe draft."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from edit_map import compile_edit
import production
from production_spec import local, read
from vibe_preview import digest, encoded, inspect_run, slug


def _approved(run, project):
    state = inspect_run(run)
    if not (run / "review.json").is_file() or not state.approved(read(run, "review.json")):
        raise ValueError("需要本人对当前预演的批准，请先用 next 核对")
    episode = read(project, "episode.json")
    origin = episode.get("source_vibe_run") or {}
    key = state.review_key()
    if (episode.get("line") != "B" or episode.get("id") != state.selected["card"]["id"]
            or any(origin.get(k) != key[k] for k in ("preview_sha256", "manifest_sha256"))):
        raise ValueError("目标工程未通过 promote 接收这版预演")
    return state


def _timeline(state, edits):
    """Ripple cuts in display frames. Events are marked in the original source."""
    if not isinstance(edits, dict) or edits.keys() - state.shots.keys():
        raise ValueError("剪辑表须按已有镜号填写")
    original = compile_edit(state.storyboard, fps=30)
    if [s["id"] for s in original["shots"]] != list(state.shots):
        raise ValueError("预演时间线与分镜不符")
    rows, events = [], {}
    cursor = 0
    for beat, source in zip(state.storyboard["beats"], original["shots"], strict=True):
        sid = source["id"]
        length = state.shots[sid].frames
        if length != source["end"] - source["start"] or source["cues"]:
            raise ValueError(f"{sid} 需要等长的无字幕预演，字幕请在剪辑后挂接")
        edit = edits.get(sid, {})
        if not isinstance(edit, dict) or edit.keys() - {"in", "out", "events", "remake"}:
            raise ValueError(f"{sid} 只支持 in、out、events、remake")
        a, b = edit.get("in", 0), edit.get("out", length)
        if type(a) is not int or type(b) is not int or not 0 <= a < b <= length:
            raise ValueError(f"{sid} 裁点必须在原片 [0,{length}) 内，出点不计入")
        marks = edit.get("events", {})
        if not isinstance(marks, dict):
            raise ValueError(f"{sid} events 应按事件名填写原片帧号")
        existing = [(e["name"], e["frame"] - source["start"]) for e in source["events"]]
        for name, f in [*existing, *marks.items()]:
            if not isinstance(name, str) or not name.strip() or name in events:
                raise ValueError(f"{sid} 事件名须非空且全片唯一 {name}")
            if type(f) is not int or not a <= f < b:
                raise ValueError(f"{sid} 事件 {name} 在保留区间 [{a},{b}) 之外")
            events[name] = (cursor + f - a) / 30
        fields = {k: beat[k] for k in ("role", "who", "action", "visible_result", "continuity", "audio_cue")
                  if k in beat}
        description = "。".join(fields[k] for k in ("who", "action", "visible_result", "continuity")
                               if fields.get(k))
        if "remake" in edit:
            if not isinstance(edit["remake"], str) or not edit["remake"].strip():
                raise ValueError(f"{sid} 请说明补拍要求")
            description += "。补拍要求为" + edit["remake"]
        rows.append(dict(shot_id=sid, subject_action=description, start_frame=cursor,
                         end_frame=cursor+b-a, reference_range=[a, b], **fields))
        cursor += b-a
    return dict(fps=30, durationFrames=cursor, shots=rows, events=events, hasAudio=False)


def _copy(source, dest, expected):
    dest.parent.mkdir(exist_ok=True)
    shutil.copyfile(source, dest)
    if digest(dest) != expected:
        raise ValueError(f"{dest.name} 与批准版本不符，请恢复原始文件")


def handoff(run: Path, project: Path, *, name="animatic", edit=None):
    """Build in isolation. A failed import cannot strand a user's production job."""
    run, project = run.resolve(), project.resolve()
    state = _approved(run, project)
    if not slug(name):
        raise ValueError("剪辑版名称须使用小写英文字母开头的短名")
    if edit:
        edit = edit.resolve()
    edits = read(edit.parent, edit.name) if edit else {}
    timeline = _timeline(state, edits)
    parent = project / ".production"
    target = parent / name
    if parent.is_symlink() or target.is_symlink() or target.exists():
        raise ValueError("剪辑目录为链接或已有同名版本，请用 --name 另取名称")
    parent.mkdir(exist_ok=True)
    spec = dict(timeline="src/timeline.json", project_id=state.storyboard["id"], aspect_ratio="9:16",
                backends={"local": dict(revision="1", fps=[30], aspects=["9:16"],
                                        controls=["source"], required=["source"])},
                assets={}, shots={})
    with TemporaryDirectory(dir=parent) as tmp:
        work = Path(tmp) / "cut"
        (work / "src").mkdir(parents=True)
        (work / "src/timeline.json").write_bytes(encoded(timeline))
        (work / "reference.json").write_bytes(encoded(dict(**state.review_key(), edits=edits)))
        for sid, shot in state.shots.items():
            src = f"src/{sid}.tsx"
            _copy(local(project, f"src/roughcut_shots/{sid}.tsx"), work / src, shot.source)
            spec["assets"][sid] = dict(role="source", file=src)
            spec["shots"][sid] = dict(backend="local", refs=[sid])
        config = "production.json"
        (work / config).write_bytes(encoded(spec))
        for row in timeline["shots"]:
            sid = row["shot_id"]
            if "remake" in edits.get(sid, {}):
                continue
            proxy = state.cached[sid]
            path = f"takes/{sid}.mp4"
            _copy(local(run, proxy["file"]), work / path, proxy["sha256"])
            job = production.claim(work, config, sid)
            result = production.accept(work, config, job["job"], path, row["reference_range"][0],
                                       "预演占位，剪辑后仍需复看")
            if result["media"]["frames"] != state.shots[sid].frames:
                raise ValueError(f"{sid} 预演实际帧数不符")
        plan = production.plan(work, config)
        if plan["issues"]:
            raise ValueError(str(plan["issues"]))
        if plan["ready"]:
            production.conform(work, config)
        if _approved(run, project).review_key() != state.review_key():
            raise ValueError("导入期间预演版本发生变化")
        work.rename(target)
    return dict(workspace=str(target), frames=timeline["durationFrames"], events=timeline["events"],
                shots={s["shot_id"]: s["status"] for s in plan["shots"]},
                needs_visual_review=True, next="用 studio.py 对 workspace 运行 production plan")
