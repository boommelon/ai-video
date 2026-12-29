"""Studio commands for action planning, offline rehearsal and return inspection."""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
from math import gcd, isfinite
from tempfile import TemporaryDirectory

if __package__:
    from . import stage_render as render
else:
    import stage_render as render


def register(sub):
    plan = sub.add_parser("direct", help="Compose exploratory and shot-directed prompts")
    plan.add_argument("brief")
    plan.add_argument("--refs", help="Author-supplied reference list JSON")
    plan.add_argument("--scale", action="store_true", help="Add a shared height scale board")
    plan.add_argument("--out")
    stage = sub.add_parser("stage", help="Solve poses, choose cameras and prepare motion controls")
    stage.add_argument("scene")
    stage.add_argument("--brief", help="Require one timed direction per camera shot")
    stage.add_argument("--size", nargs=2, type=int, default=(640,360), metavar=("W","H"))
    stage.add_argument("--drawings", type=int, help="Optional exact pose budget")
    stage.add_argument("--max-hold", type=int, default=3)
    stage.add_argument("--out", help="New directory for offline rehearsal")
    stage.add_argument("--guides", action="store_true", help="Export per-shot motion JSON and SVG sheets")
    stage.add_argument("--guide-video", action="store_true", help="Include guides and silent per-shot MP4s")
    stage.add_argument("--sound", action="store_true", help="Render dry stereo contacts")
    stage.add_argument("--maps", nargs="+", type=int, help="Export overhead diagrams for frames")
    stage.add_argument("--stills", nargs="+", type=int, help="Export before, after and controls for frames")
    stage.add_argument("--passes", nargs="+", choices=("pose","beauty","depth","masks","effects"),
                       help="Encode silent motion references")
    compare = sub.add_parser("pose-diff", help="Inspect COCO-18 frame data against the planned cut")
    compare.add_argument("bundle", help="bundle.json from stage")
    compare.add_argument("observed", help="JSON with width, height, fps and poses in pixel coordinates")
    compare.add_argument("--max-lag", type=int, default=3)
    compare.add_argument("--out")
    detect = sub.add_parser("pose-read", help="Extract COCO-18 observations locally with RTMO-S")
    detect.add_argument("source", help="Video or sequential numbered PNG frames")
    detect.add_argument("--model", required=True, type=Path, help="Trusted local RTMO-S ONNX file")
    detect.add_argument("--fps", type=int, help="Required for PNG input")
    detect.add_argument("--threshold", type=float, default=.45)
    detect.add_argument("--out", required=True)
    study = sub.add_parser("take-study", help="Compare complete paired trials and retain failures")
    study.add_argument("study")


def local(project, filename):
    file = (project / filename).resolve()
    if not file.is_relative_to(project.resolve()) or file == project.resolve():
        raise ValueError(f"choose a file under the project: {filename}")
    return file


def read(project, filename):
    return json.loads(local(project, filename).read_text(encoding="utf-8-sig"))


@contextmanager
def export_dir(project, name):
    output = local(project, name)
    if output.exists() or (project/name).is_symlink():
        raise ValueError(f"already exists: {name}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp)/"staged"
        folder.mkdir()
        yield folder
        if output.exists() or output.is_symlink():
            raise ValueError("another export claimed this directory")
        folder.rename(output)


def _direct(project, args):
    if __package__:
        from .action_direction import direct
    else:
        from action_direction import direct

    result = direct(read(project,args.brief))
    if args.scale and not args.refs:
        raise ValueError("--scale requires --refs")
    if not args.out:
        if args.refs:
            raise ValueError("use --out for the reference images")
        return result
    with export_dir(project,args.out) as folder:
        if args.refs:
            if __package__:
                from .reference_board import build_board, build_scale
            else:
                from reference_board import build_board, build_scale
            items = read(project, args.refs)
            if not isinstance(items, list):
                raise ValueError("reference list must be an array")
            boards = [build_board(items, project, folder/"board.png")]
            if args.scale:
                boards.append(build_scale(items, project, folder/"scale.png"))
            result["boards"] = boards
            header = "\n".join(b["prompt_prefix"] for b in boards)
            (folder/"references.txt").write_text(header+"\n", encoding="utf-8")
        if args.refs:
            for kind in ("open","guided"):
                result[kind] = header + "\n" + result[kind]
        _write_direction(result,folder)
    return dict(folder=args.out, shots=len(result["shots"]), review=result["review"])


def _write_direction(result, folder):
    if __package__:
        from .take_study import make_trial
    else:
        from take_study import make_trial

    render.save_json(folder/"direction.json",result)
    render.save_json(folder/"trial.json",dict(trials=[make_trial(result,trial_id="pair-1")]))
    for kind in ("open","guided"):
        (folder/f"{kind}.txt").write_text(result[kind],encoding="utf-8",newline="\n")


def _performance(bundle, start, stop):
    """Localize a choice and its lasting consequences, even without a video guide."""
    action = bundle.get("acting")
    if not action or stop <= action["start"]:
        return None
    end = max(action["ready"].values())
    if start > end and not action["plant"] and "transfer" not in action:
        return None
    description = {"accept":"共持后接收方带走物件", "refuse":"共持后递出方收回物件",
                   "resist":"受方顶住来力", "yield":"受方随力退让"}[action["choice"]]
    if action["plant"]:
        description += "，受方双脚留在原位"
    moments = {"peak":action["peak"], "release":action["end"], **{
        f"ready.{name}":frame for name,frame in action["ready"].items()}}
    return dict(event=action["event"], choice=action["choice"], description=description,
                frames={k:v-start for k,v in moments.items() if start <= v < stop},
                empty_wrist=action.get("empty_wrist"))


def _timeline(bundle, direction, name):
    """Use the same boundaries as the ordinary shotlist and shared edit tooling."""
    if __package__:
        from .shotlist_gate import validate_shotlist
    else:
        from shotlist_gate import validate_shotlist

    w,h,fps = bundle["width"],bundle["height"],bundle["fps"]
    scale = gcd(w,h)
    shots = []
    if direction and len(direction["shots"]) != len(bundle["shots"]):
        raise ValueError("brief and camera plan have different shot counts")
    for i,shot in enumerate(bundle["shots"]):
        a,b = shot["start"],shot["end"]
        if direction:
            text = direction["shots"][i]
            if (text.get("start"),text.get("end")) != (a,b):
                raise ValueError(f"brief shot {i+1} must match camera interval [{a},{b})")
            subject = text["prompt"]
        else:
            ids = [e["id"] for e in bundle["events"] if a <= e["start"] < b]
            subject = ", ".join(ids) if ids else shot["name"]
        shots.append(dict(shot_id=f"S{i+1:02}", t0=a/fps, t1=b/fps, duration_frames=b-a,
                          start_frame=a, end_frame=b, subject_action=subject,
                          camera=shot["camera"],scene_id=name,reference_renderer="three_webgl"))
        if performed := _performance(bundle, a, b):
            shots[-1]["acting"] = performed
            if not direction:
                shots[-1]["subject_action"] += "。" + performed["description"]
    plan = dict(project_id=name, aspect_ratio=f"{w//scale}:{h//scale}",fps=fps,
                shots=shots, durationFrames=len(bundle["frames"]),
                events={e["id"]:e["start"]/fps for e in bundle["events"]},
                audio_plan=dict(cut_to_picture=True,boundaries_frames=[0]+[s["end"] for s in bundle["shots"]]))
    report = validate_shotlist(plan)
    if not report["ok"]:
        raise ValueError("; ".join(report["errors"]))
    return plan


def _stage(project, args):
    if __package__:
        from .stage_bundle import compile_stage
    else:
        from stage_bundle import compile_stage

    video = getattr(args, "guide_video", False)
    guides = getattr(args, "guides", False) or video
    if not args.out and (args.passes or args.stills or args.sound or args.maps or guides):
        raise ValueError("media export needs --out")
    if guides and any(Path(p).is_absolute() for p in (args.scene, args.brief, args.out) if p):
        raise ValueError("use project-relative paths for guides")
    scene = read(project, args.scene)
    scene_name = Path(args.scene).stem
    if "base" in scene and "actors" not in scene:
        if (set(scene) != {"base", "acting"} or not isinstance(scene["base"], str)
                or Path(scene["base"]).is_absolute()):
            raise ValueError("a stage variation needs just a project-relative base and acting")
        base = read(project, scene["base"])
        if not isinstance(base, dict) or "actors" not in base:
            raise ValueError("base must name a complete stage scene")
        scene_name = Path(scene["base"]).stem
        scene = dict(base, acting=scene["acting"])
    bundle = compile_stage(scene, *args.size, drawings=args.drawings,
                           max_hold=args.max_hold)
    direction = None
    if args.brief:
        if __package__:
            from .action_direction import direct
        else:
            from action_direction import direct
        direction = direct(read(project,args.brief))
        bundle["directions"] = direction["shots"]
    plan = _timeline(bundle,direction,scene_name)
    n = len(bundle["frames"])
    if any(f < 0 or f >= n for f in (args.stills or []) + (args.maps or [])):
        raise ValueError("sample frame outside performance")
    report = bundle["report"]
    summary = dict(frames=n, fps=bundle["fps"], drawings=report["drawings"], shots=bundle["shots"],
                   contacts=[dict(id=c["id"], before_m=max(m["before_m"] for m in c["samples"]),
                                  after_m=max(m["after_m"] for m in c["samples"]),
                                  shift_m=max(m["shift_m"] for m in c["samples"]))
                             for c in report["contacts"]],
                   minimum_drawings=report["minimum_drawings"], limits=report["limits"],
                   foley=bundle["foley"])
    if bundle.get("witness"):
        summary["witness"] = {key:bundle["witness"][key] for key in ("hits","crossings")}
    if "acting" in bundle:
        summary["acting"] = bundle["acting"]
    if not args.out:
        return summary
    with export_dir(project,args.out) as folder:
        if guides:
            if __package__:
                from .stage_guides import export_guides
            else:
                from stage_guides import export_guides
            names = export_guides(folder, bundle, plan, scene["directing"].get("bodies", ()), video=video)
            summary["guides"] = {k:(Path(args.out)/name).as_posix() for k,name in names.items()}
        if direction:
            _write_direction(direction,folder)
        render.save_json(folder/"shotlist.json",plan)
        render.save_json(folder/"bundle.json",bundle)
        render.viewer(bundle,folder/"stage.html")
        controls = folder/"pose"
        controls.mkdir()
        for f, data in enumerate(bundle["poses"]):
            render.save_json(controls/f"{f:06}_keypoints.json",data)
        if args.sound:
            render.sound(bundle, folder)
        if args.maps:
            if __package__:
                from .blocking_map import layout
            else:
                from blocking_map import layout
            for f in args.maps:
                image, info = layout(bundle,f)
                image.save(folder/f"map-{f}.png")
                render.save_json(folder/f"map-{f}.json",info)
        if args.passes or args.stills:
            render.export(bundle,folder,args.passes or [],args.stills or [])
    return dict(summary,folder=args.out)


def _pose_rows(doc):
    h = doc["height"]
    frames = []
    for row in doc["poses"]:
        people = []
        for person in row["people"]:
            points = person["pose_keypoints_2d"]
            if len(points) != 54:
                raise ValueError("expected pixel COCO-18 triplets")
            people.append([(points[i]/h, points[i+1]/h, points[i+2]) for i in range(0,54,3)])
        frames.append(people)
    return frames


def _reference_actors(bundle):
    if __package__:
        from .stage_pose import actor_order
    else:
        from stage_pose import actor_order
    actors = actor_order(bundle)
    if not 1 <= len(actors) <= 2:
        raise ValueError("expected one or two actors in rehearsal")
    n = len(bundle["poses"])
    expected = [[i] for i in range(len(actors))]
    for f, pose in enumerate(bundle["poses"]):
        if [p.get("person_id") for p in pose["people"]] != expected:
            raise ValueError(f"reference person_id mismatch at F{f}")
    cursor = 0
    for shot in bundle["shots"]:
        a, b = shot["start"], shot["end"]
        if not (type(a) is type(b) is int and cursor == a < b <= n):
            raise ValueError("expected contiguous shot boundaries")
        cursor = b
    if not n or cursor != n:
        raise ValueError("shots must cover the entire rehearsal")
    for event in bundle["events"]:
        a, b = event["start"], event["end"]
        if not (type(a) is type(b) is int and 0 <= a < b <= n):
            raise ValueError("event outside rehearsal")
    return actors


def inspect_return(bundle, observed, max_lag):
    if __package__:
        from .pose_compare import compare
    else:
        from pose_compare import compare
    if __package__:
        from .stage_pose import JOINTS
    else:
        from stage_pose import JOINTS

    for doc in (bundle,observed):
        if type(doc["fps"]) not in (float,int) or not isfinite(doc["fps"]) or doc["fps"] <= 0:
            raise ValueError("invalid fps")
        for key in ("width","height"):
            if type(doc[key]) is not int or doc[key] <= 0:
                raise ValueError(f"invalid {key}")
    if (bundle["width"]*observed["height"] != observed["width"]*bundle["height"]
            or bundle["fps"] != observed["fps"] or len(observed["poses"]) != len(bundle["poses"])):
        raise ValueError("supply the same framing, fps and frame count, including empty detection frames")
    reference, actual = _pose_rows(bundle), _pose_rows(observed)
    actors = _reference_actors(bundle)
    def endpoint(name):
        actor,joint = name.split(".")
        return [actors.index(actor), JOINTS.index(joint)]

    shots = []
    for shot in bundle["shots"]:
        a,b = shot["start"],shot["end"]
        events = [dict(id=e["id"], frame=e["start"]-a, a=endpoint(e["a"]), b=endpoint(e["b"]))
                  for e in bundle["events"] if a <= e["start"] < b]
        result = compare(reference[a:b], actual[a:b], events=events,max_lag=max_lag)
        shots.append(dict(start=a,end=b,camera=shot["name"],result=result))
    return dict(actors=actors,shots=shots,units="canvas_height",timebase="shot_local",
                detection=observed.get("detection"),needs_review=True)


def command(project, args):
    if args.cmd == "direct":
        return _direct(project, args)
    if args.cmd == "stage":
        return _stage(project, args)
    if args.cmd == "take-study":
        if __package__:
            from .take_study import summarize
        else:
            from take_study import summarize
        return summarize(read(project,args.study))
    if args.cmd == "pose-read":
        if __package__:
            from .stage_detect import detect
        else:
            from stage_detect import detect
        with export_dir(project,args.out) as folder:
            data = detect(local(project,args.source),args.model,fps=args.fps,threshold=args.threshold)
            render.save_json(folder/"observed.json",data)
        return dict(folder=args.out,frames=len(data["poses"]),
                    empty=len(data["detection"]["empty_frames"]),
                    crowded=data["detection"]["crowded_frames"],fps=data["fps"])
    bundle, observed = read(project,args.bundle),read(project,args.observed)
    difference = inspect_return(bundle,observed,args.max_lag)
    if args.out:
        if __package__:
            from .pose_sheet import review_html
        else:
            from pose_sheet import review_html
        with export_dir(project,args.out) as folder:
            render.save_json(folder/"diff.json",difference)
            (folder/"review.html").write_text(review_html(bundle,observed,difference), encoding="utf-8")
        return dict(folder=args.out,timing=[s["result"]["timing"] for s in difference["shots"]])
    return difference
