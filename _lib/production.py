"""Local shot reservations and editorial handoff. Never submits to a provider."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing, contextmanager
from copy import deepcopy
import json
import sqlite3
from uuid import uuid4

from action_select_media import count_frames
from capture import trim
from media_tools import stage_outputs
from production_spec import REPAIRS, from_edit, keys, layers, load, local, read
from shotlist_gate import validate_shotlist
from vibe_preview import digest, encoded, fingerprint


@contextmanager
def ledger(root, *, write=False):
    path = local(root, ".production/jobs.sqlite3")
    if not write and not path.exists():
        yield None
        return
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
    target = path if write else path.as_uri() + "?mode=ro"
    try:
        with closing(sqlite3.connect(target, uri=not write, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            if write:
                db.execute("BEGIN IMMEDIATE")
                db.execute("""CREATE TABLE IF NOT EXISTS jobs(
                    id TEXT PRIMARY KEY, sid TEXT, recipe TEXT, repair TEXT, request TEXT,
                    status TEXT, reason TEXT, note TEXT, media TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
                db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_active
                              ON jobs(sid) WHERE status='active'""")
            yield db
    except sqlite3.Error as exc:
        raise RuntimeError(f"production ledger unavailable: {exc}") from exc


def history(db):
    if db is None or not db.execute("SELECT 1 FROM sqlite_master WHERE name='jobs'").fetchone():
        return []
    return [dict(row) for row in db.execute("SELECT * FROM jobs ORDER BY rowid DESC")]


def _state(root, item, jobs, limits, total):
    active = next((j for j in jobs if j["status"] == "active"), None)
    if active:
        item.update(job=active["id"], current=active["recipe"] == item["key"])
        return "active" if item["current"] else "superseded"
    if item["issues"]:
        return "blocked"
    for job in jobs:
        if job["status"] == "accepted" and job["recipe"] == item["key"]:
            m = json.loads(job["media"])
            path = local(root, m["file"])
            item.update(job=job["id"], media=m)
            if not path.is_file() or digest(path) != m["sha256"]:
                item["issues"].append(f"恢复已选素材 {m['file']}，禁止自动重抽")
                return "restore"
            # Old ledgers allowed slipping a pinned edge or a baked overlay.
            # Keep the file and the attempt, but require a conformable edit.
            accepted = json.loads(job["request"])
            if "roll" in accepted:
                item["roll_job"] = accepted["roll"]["jobs"][0]
            try:
                window = trim(accepted, m["frames"], m["start"])
                if window != (m["start"], m["stop_exclusive"]):
                    raise ValueError("stored end disagrees with shot length")
            except ValueError as exc:
                item["issues"].append(f"{exc}. Use revise --start on {job['id']}")
                return "retrim"
            return "reuse"
    for job in jobs:
        reason = job["reason"]
        if reason and reason != "transport" and json.loads(job["repair"])[reason] == item["repair"][reason]:
            item.update(failure=dict(job=job["id"], reason=reason, note=job["note"]))
            item["issues"].append(REPAIRS[reason])
            return "revise"
    if total >= limits.get("total", total+1) or len(jobs) >= limits.get("per_shot", len(jobs)+1):
        item["issues"].append("本镜或项目的领取次数已达限额")
        return "limit"
    return "ready"


def inspect(root, name, db, *, loaded=None):
    spec, board, result, order = loaded or load(root, name)
    records = history(db)
    grouped = defaultdict(list)
    for job in records:
        grouped[job["sid"]].append(job)
    rows = {r["shot_id"]: r for r in result["shots"]}
    limits = spec.get("limits", {})
    blocked_inputs = set()
    for sid in order:
        row = rows[sid]
        req = row["request"]
        upstream = {}
        for parent in spec.get("depends_on", {}).get(sid, []):
            if rows[parent]["status"] != "reuse":
                row["issues"].append(f"等待上游 {parent}")
            else:
                upstream[parent] = rows[parent]["media"]
        req["upstream"] = upstream
        model = spec.get("backends", {}).get(req["backend"], {}).get("model", req["backend"])
        req["model"] = model
        row["key"], row["repair"] = keys(req, model)
        row["post_layers"] = []
        try:
            row["post_layers"] = layers(spec, root, sid, req["duration_frames"])
        except (ValueError, OSError) as exc:
            row["post_error"] = str(exc)
        if row["issues"]:
            blocked_inputs.add(sid)
        row["attempts"] = len(grouped[sid])
        row["status"] = _state(root, row, grouped[sid], limits, len(records))
        row["ready"] = row["status"] == "ready"
    # A pending multi-shot packet commits to timing and controls across every
    # member. After acceptance, only the individual usable picture is reused.
    active = {j["id"]:j for j in records if j["status"] == "active"}
    positions = {sid:i for i,sid in enumerate(rows)}
    for item in rows.values():
        if item.get("job") not in active:
            continue
        saved = json.loads(active[item["job"]]["request"])
        if "roll" not in saved:
            continue
        roll = saved["roll"]
        ids = roll["shot_ids"]
        first = positions.get(ids[0], -1)
        current = result["shots"][first:first+len(ids)]
        if _roll_inputs(current) != roll["inputs"] or blocked_inputs.intersection(ids):
            item.update(status="superseded", current=False)
        item["individual_request"] = item["request"]
        item["request"] = saved
    result["issues"] = [f"{s['shot_id']}: {msg}" for s in rows.values()
                        for msg in s["issues"] + ([s["post_error"]] if "post_error" in s else [])]
    result.update(limits=limits, attempts=len(records),
                  ready=all(r["status"] == "reuse" and "post_error" not in r for r in rows.values()))
    return board, result


def plan(root, name="production.json"):
    with ledger(root) as db:
        _, result = inspect(root, name, db)
    for row in result["shots"]:
        row.pop("repair")
    return result


def _find(result, sid):
    for item in result["shots"]:
        if item["shot_id"] == sid:
            return item
    raise ValueError(f"unknown shot: {sid}")


def _reserve(db, job, row, request):
    db.execute("""INSERT INTO jobs(id,sid,recipe,repair,request,status)
                  VALUES (?,?,?,?,?,'active')""",
               (job, row["shot_id"], row["key"], json.dumps(row["repair"]), json.dumps(request)))


def _roll_inputs(rows):
    return fingerprint([(r["shot_id"], r["recipe_id"], r["key"]) for r in rows])


def roll(root, name, ids, *, reserve=False, expect=None):
    from shot_roll import layout
    with ledger(root, write=reserve) as db:
        loaded = load(root, name)
        _, plan = inspect(root, name, db, loaded=loaded)
        rows, result = layout(plan["shots"], ids, loaded[0])
        if expect is not None and result["plan_sha256"] != expect:
            raise ValueError("roll inputs changed, review the new plan")
        if "total" in plan["limits"] and plan["attempts"] + len(ids) > plan["limits"]["total"]:
            raise ValueError("roll exceeds remaining shot reservations")
        if reserve:
            jobs = [uuid4().hex for row in rows]
            result["jobs"] = dict(zip(ids, jobs, strict=True))
            for i, (row, slot) in enumerate(zip(rows, result["request"]["shots"], strict=True)):
                # The first ledger record retains the complete execution packet.
                link = dict(jobs=jobs, index=i, plan_sha256=result["plan_sha256"],
                            inputs=_roll_inputs(rows), shot_ids=ids)
                if i == 0:
                    link["packet"] = result["request"]
                capture = {k:result["request"][k] for k in ("duration_frames","duration_s")}
                capture.update({k:slot[k] for k in ("start","stop_exclusive","events","overlays")})
                _reserve(db, jobs[i], row, dict(row["request"], roll=link, capture=capture))
    return result


def claim(root, name, sid):
    with ledger(root, write=True) as db:
        _, result = inspect(root, name, db)
        row = _find(result, sid)
        if not row["ready"]:
            raise ValueError(f"{sid}: {row['status']} {row['issues']}")
        job = uuid4().hex
        _reserve(db, job, row, row["request"])
    return dict(job=job, key=row["key"], request=row["request"])


def _active(db, job):
    record = db.execute("SELECT * FROM jobs WHERE id=? AND status='active'", (job,)).fetchone()
    if not record:
        raise ValueError("unknown or closed job")
    return record


def fail(root, job, reason, note):
    # Can release an orphaned reservation even if the new board is invalid.
    if reason not in REPAIRS or not note.strip():
        raise ValueError("give a failure reason and observation")
    with ledger(root, write=True) as db:
        _active(db, job)
        db.execute("UPDATE jobs SET status='failed',reason=?,note=? WHERE id=?", (reason,note,job))
    return dict(job=job, reason=reason, next=REPAIRS[reason])


def _annotation(note, matches):
    if not matches:
        return note
    return note + "\nobserved source frames " + json.dumps(dict(matches), ensure_ascii=False)


def accept(root, name, job, file, start, note, *, matches=None):
    if (start is not None and (type(start) is not int or start < 0)) or not note.strip():
        raise ValueError("give a nonnegative in-point and observation")
    path = local(root, file)
    with ledger(root) as db:
        if db is None:
            raise ValueError("unknown job")
        record = _active(db, job)
    # Decode outside the write lock. Check the inputs again after this expensive step.
    request = json.loads(record["request"])
    if "roll" in request and start is None and not matches:
        raise ValueError("confirm the observed roll window with --start or --match")
    sha = digest(path)
    frames = count_frames(path, request["fps"], request["aspect_ratio"])
    start, stop = trim(request, frames, start, matches)
    note = _annotation(note, matches)
    media = dict(file=path.relative_to(root).as_posix(), sha256=sha, frames=frames,
                 start=start, stop_exclusive=stop)
    with ledger(root, write=True) as db:
        _active(db, job)
        _, result = inspect(root, name, db)
        row = _find(result, record["sid"])
        if row["status"] != "active" or row["issues"] or digest(path) != sha:
            raise ValueError("job inputs or source changed during production")
        from shot_roll import check_media
        check_media(db, job, request, media)
        db.execute("UPDATE jobs SET status='accepted',media=?,note=? WHERE id=?",
                   (json.dumps(media), note, job))
    return dict(job=job, media=media, needs_visual_review=True)


def revise(root, name, job, note, *, start=None, reason=None, matches=None):
    """Correct a trim or withdraw an accepted take without changing the generation inputs."""
    if not note.strip() or sum((start is not None, reason is not None, bool(matches))) != 1:
        raise ValueError("supply a note and one of start, match or reason")
    with ledger(root, write=True) as db:
        _, result = inspect(root, name, db)
        row = next((r for r in result["shots"] if r.get("job") == job), None)
        if not row or row["status"] not in ("reuse","restore","retrim"):
            raise ValueError("expected currently selected job")
        if reason:
            if reason not in REPAIRS or reason == "transport":
                raise ValueError("expected a creative reason for withdrawal")
            db.execute("UPDATE jobs SET status='withdrawn',reason=?,note=? WHERE id=?", (reason,note,job))
        else:
            m = row["media"]
            if row["status"] == "restore":
                raise ValueError("restore the source and use a valid in-point")
            from shot_roll import check_media
            request = json.loads(db.execute("SELECT request FROM jobs WHERE id=?", (job,)).fetchone()[0])
            start, stop = trim(request, m["frames"], start, matches)
            note = _annotation(note, matches)
            m.update(start=start, stop_exclusive=stop)
            check_media(db, job, request, m)
            db.execute("UPDATE jobs SET media=?,note=note||char(10)||? WHERE id=?",
                       (json.dumps(m), f"trim [{start},{stop}): {note}",job))
    if reason:
        return dict(job=job, status="withdrawn")
    return dict(job=job, status="trimmed", media=m, needs_visual_review=True)


def _bind(root, name):
    with ledger(root) as db:
        board, result = inspect(root, name, db)
    if not result["ready"]:
        missing = [s["shot_id"] for s in result["shots"] if s["status"] != "reuse" or s.get("post_error")]
        raise ValueError(f"incomplete picture: {missing} {result['issues']}")
    return board, result


def action_form(root, name):
    import action_select
    board, result = _bind(root, name)
    return action_select.draft(board, [(r["shot_id"], root/r["media"]["file"])
                                       for r in result["shots"] if r["request"]["action"]], root)


def conform(root, name, reviews=None):
    board, result = _bind(root, name)
    hz = board["fps"]
    if any(r["request"]["action"] for r in result["shots"]):
        if not reviews:
            raise ValueError("structured action needs production action-form and completed --reviews")
        import action_select
        review = read(root, reviews)
        for take in review["takes"]:
            local(root, take["file"])
        windows = {r["shot_id"]: (r["roll_job"], r["media"]) for r in result["shots"] if r.get("roll_job")}
        report, board = action_select.select(board, review, root, roll_windows=windows)
        if not board:
            raise ValueError(f"action selection incomplete: {report}")
    bound = deepcopy(board)
    for shot, row in zip(bound["shots"], result["shots"], strict=True):
        m = row["media"]
        start = m["start"]
        length = row["request"]["duration_frames"]
        if row["request"]["action"] and (shot["src_clip_id"] != m["sha256"]
                                          or round(shot["src_t0"]*hz) != start):
            raise ValueError(f"{row['shot_id']}: reviewed selection differs from accepted window. "
                             f"Check digest, then revise {row['job']} --start {round(shot['src_t0']*hz)}")
        shot.update(src_clip=shot.get("src_clip", m["file"]), src_clip_id=m["sha256"], src_start_frame=start,
                    src_t0=start/hz, src_t1=(start+length)/hz, src_clip_duration_s=m["frames"]/hz,
                    duration_frames=length, post_layers=row["post_layers"])
    if "action_selection_sha256" in bound:
        from action_board import selection_id
        bound["action_selection_sha256"] = selection_id(bound)
    report = validate_shotlist(bound)
    if not report["ok"]:
        raise ValueError(str(report["errors"]))
    return bound


def initialize(root, name, args):
    """Start from a real shotlist or edit, requiring explicit backend capabilities."""
    if args.board:
        board = read(root, args.board)
        spec = dict(board=args.board)
    else:
        if not args.aspect:
            raise ValueError("--timeline needs --aspect W:H")
        spec = dict(timeline=args.timeline, project_id=args.project_id or root.name,
                    aspect_ratio=args.aspect)
        board = from_edit(read(root, args.timeline), args.aspect, spec["project_id"])
    shots = {shot["shot_id"]: {} for shot in board["shots"]}
    if not shots or len(shots) != len(board["shots"]):
        raise ValueError("expected distinct shot IDs")
    spec.update(shots=shots, backends={}, assets={}, depends_on={}, post_layers={},
                limits=dict(per_shot=2, total=2*len(shots)))
    if getattr(args, "handles", None) is not None:
        if min(args.handles) < 0:
            raise ValueError("expected nonnegative --handles")
        for shot in shots.values():
            shot["handles"] = args.handles
    if getattr(args, "guides", None):
        if not args.board:
            raise ValueError("--guides requires the exported stage --board")
        from stage_guides import bind_guides
        bind_guides(root, board, spec, args.guides)
    dest = local(root, name)
    with stage_outputs([dest]) as staged:
        staged[dest].write_bytes(encoded(spec))
        load(root, staged[dest].relative_to(root).as_posix())
    return dict(spec=name, shots=len(shots), next="登记实际后端能力并逐镜绑定，再执行 plan")


def add_commands(parser):
    parser.add_argument("--spec", default="production.json")
    commands = parser.add_subparsers(dest="operation", required=True)
    p = commands.add_parser("init")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--board")
    source.add_argument("--timeline")
    p.add_argument("--aspect")
    p.add_argument("--project-id")
    p.add_argument("--handles", nargs=2, type=int, metavar=("HEAD", "TAIL"),
                   help="Allow longer takes with at least these many spare frames")
    p.add_argument("--guides", help="Bind the per-shot motion references exported by stage")
    p = commands.add_parser("ingest", help="Conform a local take to a silent picture, keeping a source map")
    p.add_argument("file")
    p.add_argument("--from-fps", required=True, help="Verified source fps (integer or ratio)")
    p.add_argument("--fps", type=int, required=True, help="Target presentation fps")
    p.add_argument("--size", type=int, nargs=2, required=True, metavar=("WIDTH", "HEIGHT"))
    p.add_argument("--pin", type=int, nargs="+", default=[], help="Source frames that must survive")
    p.add_argument("--out", required=True)
    p = commands.add_parser("roll", help="Plan a single take with adjacent shots, optionally reserve them")
    p.add_argument("shots", nargs="+")
    p.add_argument("--claim", action="store_true", help="Reserve all shot IDs in one local transaction")
    p.add_argument("--expect", help="Require a previously reviewed roll plan_sha256")
    commands.add_parser("plan")
    commands.add_parser("history")
    commands.add_parser("claim").add_argument("shot")
    p = commands.add_parser("fail")
    p.add_argument("job")
    p.add_argument("reason", choices=REPAIRS.keys())
    p.add_argument("--note", required=True)
    p = commands.add_parser("accept")
    p.add_argument("job")
    p.add_argument("file")
    position = p.add_mutually_exclusive_group()
    position.add_argument("--start", type=int, help="Use this source frame instead of the planned in-point")
    position.add_argument("--match", nargs=2, action="append", metavar=("EVENT", "SOURCE_FRAME"))
    p.add_argument("--note", required=True)
    p = commands.add_parser("revise")
    p.add_argument("job")
    p.add_argument("--note", required=True)
    change = p.add_mutually_exclusive_group(required=True)
    change.add_argument("--start", type=int)
    change.add_argument("--match", nargs=2, action="append", metavar=("EVENT", "SOURCE_FRAME"))
    change.add_argument("--reason", choices=sorted(set(REPAIRS) - {"transport"}))
    for op in ("action-form", "conform", "track", "picture"):
        p = commands.add_parser(op)
        p.add_argument("--out", required=True)
        if op != "action-form":
            p.add_argument("--reviews")
        if op == "track":
            p.add_argument("--regions", required=True, help="Shot-local seeds for offline region tracking")
        if op == "picture":
            p.add_argument("--replace", action="store_true")
            p.add_argument("--regions", help="Reframe the accepted cut before compositing post layers")
            p.add_argument("--size", type=int, nargs=2, required=True, metavar=("WIDTH", "HEIGHT"))


def camera_path(root, regions, board):
    if not regions:
        return None
    from framing import plan_framing, source_edit
    spec = read(root, regions)
    if "source_edit" in spec and spec["source_edit"] != source_edit(board):
        raise ValueError("stale tracked regions: check seeds and rerun production track")
    end, cuts = 0, []
    for shot in board["shots"]:
        end += shot["duration_frames"]
        cuts.append(end)
    if spec.get("cuts", cuts[:-1]) != cuts[:-1]:
        raise ValueError(f"regions.cuts must follow the picture edit: {cuts[:-1]}")
    plan = plan_framing(dict(spec, cuts=cuts[:-1]))
    if not plan["ok"]:
        raise ValueError(f"framing conflict: {plan['errors'][:3]}")
    if len(plan["views"]) != end:
        raise ValueError(f"expected {end} camera frames")
    return plan


def command(root, args):
    name, op = args.spec, args.operation
    if op == "roll":
        return roll(root, name, args.shots, reserve=args.claim, expect=args.expect)
    if op == "ingest":
        from take_ingest import ingest
        return ingest(root, args)
    if op == "init":
        return initialize(root, name, args)
    if op == "history":
        with ledger(root) as db:
            return [{k: json.loads(v) if k in ("request","media") and v else v
                     for k,v in row.items() if k != "repair"} for row in history(db)]
    if op == "plan":
        return plan(root, name)
    if op == "claim":
        return claim(root, name, args.shot)
    if op == "fail":
        return fail(root, args.job, args.reason, args.note)
    if op in ("accept", "revise"):
        matches = [(event, int(frame)) for event, frame in args.match or []]
        if op == "accept":
            return accept(root, name, args.job, args.file, args.start, args.note, matches=matches)
        return revise(root, name, args.job, args.note, start=args.start, reason=args.reason, matches=matches)
    out = local(root, args.out)
    if op == "action-form":
        with stage_outputs([out]) as staged:
            staged[out].write_bytes(encoded(action_form(root, name)))
        return dict(review_form=args.out)
    board = conform(root, name, args.reviews)
    if op == "conform":
        with stage_outputs([out]) as staged:
            staged[out].write_bytes(encoded(board))
        return dict(board=args.out)
    if op == "track":
        try:
            from framing_tracking import track_regions
        except ImportError as exc:
            raise ValueError(f"install the extended media dependencies for tracking: {exc}") from exc
        seeds = read(root, args.regions)
        with stage_outputs([out]) as staged:
            regions = track_regions(root, board, seeds)
            if board != conform(root, name, args.reviews) or seeds != read(root, args.regions):
                raise ValueError("tracking inputs changed during analysis")
            staged[out].write_bytes(encoded(regions))
        return dict(regions=args.out, frames=regions["frame_count"], tracks=len(regions["tracks"]),
                    needs_visual_review=True)
    from production_media import render_picture
    camera = camera_path(root, args.regions, board)
    receipt = out.with_suffix(".picture.json")
    if out.suffix != ".mp4":
        raise ValueError("picture requires an .mp4 destination")
    previous = None
    if args.replace and (out.exists() or receipt.exists()):
        previous = digest(out), digest(receipt)
        if (json.loads(receipt.read_bytes()).get("sha256") != previous[0] or
                any(local(root, s["src_clip"]) == out for s in board["shots"])):
            raise ValueError("cannot replace modified or original footage")
    with stage_outputs([out, receipt], replace=previous is not None) as staged:
        options = {"framing": camera} if camera else {}
        n = render_picture(board, root, staged[out], tuple(args.size), **options)
        if (board != conform(root, name, args.reviews)
                or camera != camera_path(root, args.regions, board)):
            raise ValueError("picture inputs changed during render")
        if previous and previous != (digest(out), digest(receipt)):
            raise ValueError("previous picture changed during render")
        staged[receipt].write_bytes(encoded(dict(board=board, frames=n, size=args.size,
                                                  camera_sha=fingerprint(camera),
                                                  sha256=digest(staged[out]), needs_visual_review=True)))
    return dict(picture=args.out, frames=n, silent=True, needs_visual_review=True)


def picture_issue(root, episode):
    """For episodes explicitly consuming a staged picture through public/."""
    if "production" not in episode:
        return None
    cfg = episode["production"]
    if (not isinstance(cfg, dict) or not cfg.get("picture") or
            cfg.get("mode", "direct") not in ("direct", "composition") or
            cfg.keys() - {"spec", "picture", "reviews", "regions", "mode"}):
        raise ValueError("episode.production needs picture, optional spec, regions and reviews")
    if cfg.get("mode", "direct") == "direct" and episode.get("camera"):
        raise ValueError("use production regions for direct delivery or choose mode=composition")
    name = cfg.get("spec", "production.json")
    picture = local(root, cfg["picture"])
    if not picture.is_relative_to(root / "public") or picture.suffix != ".mp4":
        raise ValueError("production.picture must be an MP4 under public/")
    master = root / episode.get("output_mp4", f"out/{episode['id']}.mp4")
    if master.resolve().is_relative_to(root / "public"):
        raise ValueError("production master must be outside public/")
    try:
        board = conform(root, name, cfg.get("reviews"))
        if any(master.resolve() == local(root,s["src_clip"]) for s in board["shots"]):
            return "master must not overlap footage"
        receipt = picture.with_suffix(".picture.json")
        if not receipt.is_file() or not picture.is_file():
            return "missing production picture or receipt"
        info = json.loads(receipt.read_bytes())
        if (info.get("board") != board or info.get("sha256") != digest(picture)
                or info.get("camera_sha") != fingerprint(camera_path(root, cfg.get("regions"), board))
                or info.get("size") != [episode["width"],episode["height"]]
                or info.get("frames") != sum(s["duration_frames"] for s in board["shots"])
                or episode["fps"] != board["fps"]):
            return "production picture is stale or incompatible"
        timeline = root / "src/timeline.json"
        if timeline.is_file():
            doc = json.loads(timeline.read_bytes())
            length = doc.get("durationFrames", doc.get("total_frames"))
            if length is None and "durationSec" in doc:
                length = round(doc["durationSec"] * board["fps"])
            if (length is not None and length != info["frames"]) or doc.get("fps",board["fps"]) != board["fps"]:
                return "production picture and episode timeline disagree"
    except (OSError, ValueError) as exc:
        return str(exc)
    return None
