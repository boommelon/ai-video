"""Local first-view recall, followed by a separate comparison of two edited versions."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
from random import SystemRandom
from shutil import copyfile
import subprocess
from uuid import uuid4

from action_select_media import inspect_video
from media_tools import find_ffmpeg
from production_spec import local, read
from stage_cli import export_dir
from vibe_preview import digest, encoded, fingerprint


DIMENSIONS = ("picture", "motion", "preference")
CHOICES = ("first", "second", "tie", "unknown")


def register(parser):
    modes = parser.add_subparsers(dest="mode", required=True)
    create = modes.add_parser("pack", help="Prepare a local, masked two-version screening")
    create.add_argument("brief")
    create.add_argument("--slots", required=True, type=int, help="One invitation per viewer")
    create.add_argument("--out", required=True)
    report = modes.add_parser("report", help="Read saved responses without contacting participants")
    report.add_argument("folder")
    report.add_argument("responses", nargs="*")
    report.add_argument("--notes", action="store_true", help="Include first-view free text in the local report")


def _label(value):
    return isinstance(value, str) and bool(value.strip())


def _validate(brief):
    fields = {"source", "versions", "change", "fps", "sound", "question", "options", "answer"}
    if not isinstance(brief, dict) or brief.keys() != fields:
        raise ValueError(f"screening requires exactly {sorted(fields)}")
    versions, options = brief["versions"], brief["options"]
    if (not isinstance(versions, dict) or len(versions) != 2 or not all(map(_label, versions))
            or not all(map(_label, versions.values()))):
        raise ValueError("versions must name two local MP4 files")
    if (not isinstance(options, list) or len(options)<2 or not all(map(_label, options))
            or len({s.strip() for s in options}) != len(options)
            or type(brief["answer"]) is not int or not 0 <= brief["answer"] < len(options)):
        raise ValueError("supply distinct answers and a zero-based answer index")
    if (brief["source"] not in ("calibration", "project") or type(brief["sound"]) is not bool
            or not _label(brief["question"]) or not _label(brief["change"])
            or type(brief["fps"]) is not int or brief["fps"] <= 0):
        raise ValueError("invalid source, sound, question, change or fps")


def _player(slot, study):
    order = [study["versions"][name] for name in slot["order"]]
    view = dict(run=study["run"], seat=slot["seat"], sound=study["sound"],
                reels=[v["copy"] for v in order], question=study["question"],
                options=[study["options"][i] for i in slot["options"]])
    # Inline only the neutral question and randomized choices. No labels, key or filenames.
    payload = json.dumps(view, ensure_ascii=True, allow_nan=False).replace("<", r"\u003c")
    template = Path(__file__).with_name("screening.html").read_text(encoding="utf-8")
    return template.replace("/*SCREENING*/null", payload).encode("utf-8")


def _stimulus(path, size, sound):
    """Hash decoded picture and, only for a sound presentation, decoded audio."""
    # A J-cut can have the same PCM samples and a different presentation
    # offset. Include film-time silence so an audible shift is not discarded.
    audio = ["-map", "0:a:0", "-af", "aresample=48000:async=1:first_pts=0",
             "-ac", "2"] if sound else []
    command = [find_ffmpeg(), "-nostdin", "-v", "error", "-xerror", "-threads", "1",
               "-copyts", "-i", path, "-map", "0:v:0", "-fps_mode", "passthrough",
               "-pix_fmt", "rgb24", *audio, "-threads", "1", "-f", "streamhash",
               "-hash", "sha256", "-"]
    result = subprocess.run(command, capture_output=True)
    if result.returncode or len(result.stdout.splitlines()) != 1 + int(sound):
        raise ValueError("could not decode the requested screening streams")
    return fingerprint([size, result.stdout.decode("ascii")])


def _revision(study):
    # Bind response IDs to the private answer key and the actual order on each seat.
    seats = [{k:v for k,v in row.items() if k != "page_sha256"} for row in study["seats"]]
    return fingerprint(dict(study, seats=seats, run=None))


def pack(root, filename, slots, target):
    brief = read(root, filename)
    _validate(brief)
    if type(slots) is not int or slots < 1:
        raise ValueError("expected positive slot count")
    rng = SystemRandom()
    versions = {}
    study = dict(brief, versions=versions, nonce=uuid4().hex, seats=[], brief_sha256=fingerprint(brief))
    with export_dir(root, target) as out:
        viewers = out/"viewers"
        viewers.mkdir()
        for name, source in brief["versions"].items():
            path = local(root, source)
            if path.suffix.lower() != ".mp4" or not path.is_file():
                raise ValueError("expected an existing local MP4")
            sha = digest(path)
            if any(v["sha256"] == sha for v in versions.values()):
                raise ValueError("the two files are identical")
            copy = viewers/(uuid4().hex+".mp4")
            copyfile(path, copy)
            n, size = inspect_video(copy, brief["fps"])
            stimulus = _stimulus(copy, size, brief["sound"])
            if any(v["stimulus"] == stimulus for v in versions.values()):
                raise ValueError("identical screening streams despite different files")
            if digest(copy) != sha or digest(path) != sha:
                raise ValueError("media changed during preparation")
            versions[name] = dict(copy=copy.name, sha256=sha, frames=n, size=size, stimulus=stimulus)
        order = list(versions)
        for n in range(slots):
            if n % 2 == 0:
                rng.shuffle(order)
            else:
                order.reverse()
            choices = list(range(len(brief["options"])))
            rng.shuffle(choices)
            study["seats"].append(dict(seat=f"{n+1:03d}", order=order.copy(), options=choices))
        study["run"] = _revision(study)
        for seat in study["seats"]:
            file = viewers/(seat["seat"]+".html")
            file.write_bytes(_player(seat, study))
            seat["page_sha256"] = digest(file)
        if read(root, filename) != brief:
            raise ValueError("brief changed during preparation")
        (out/"study.json").write_bytes(encoded(study))
    return dict(folder=target, slots=slots, study_sha256=fingerprint(study),
                source=study["source"], responses=0, local_only=True)


def _check(row, study, seats):
    required = {"run", "seat", "recall", "choice", "seen", "disrupted", *DIMENSIONS}
    if not isinstance(row,dict) or row.keys() != required or row["run"] != study["run"]:
        raise ValueError("response does not match this screening")
    number = row["seat"]
    if not isinstance(number, str) or number not in seats:
        raise ValueError("unknown seat")
    for field in ("seen", "disrupted"):
        if type(row[field]) is not bool:
            raise ValueError(f"{number}: expected boolean {field}")
    choice = row["choice"]
    if choice is not None and (type(choice) is not int or not 0 <= choice < len(study["options"])):
        raise ValueError(f"{number}: invalid option")
    if not _label(row["recall"]) or any(row[d] not in CHOICES for d in DIMENSIONS):
        raise ValueError(f"{number}: incomplete response")
    return seats[number]


def summarize(study, rows, *, notes=False):
    seats = {s["seat"]:s for s in study["seats"]}
    names = tuple(study["versions"])
    results = {name:Counter(assigned=sum(s["order"][0] == name for s in seats.values()),
                            usable=0, correct=0, other=0, unclear=0) for name in names}
    # Version names are never used as reserved response categories.
    comparisons = {d:dict(votes=dict.fromkeys(names,0), tie=0, unknown=0) for d in DIMENSIONS}
    received, excluded, recalls = set(), [], []
    for row in rows:
        seat = _check(row, study, seats)
        sid, order = seat["seat"], seat["order"]
        if sid in received:
            raise ValueError(f"duplicate response for seat {sid}")
        received.add(sid)
        if row["seen"] or row["disrupted"]:
            excluded.append(dict(seat=sid, seen=row["seen"], disrupted=row["disrupted"]))
            continue
        option = row["choice"]
        label = "unclear" if option is None else (
            "correct" if seat["options"][option] == study["answer"] else "other")
        results[order[0]]["usable"] += 1
        results[order[0]][label] += 1
        if notes:
            recalls.append(dict(seat=sid, first=order[0], recall=row["recall"], choice=label))
        for dimension in DIMENSIONS:
            preference = row[dimension]
            if preference in ("first","second"):
                comparisons[dimension]["votes"][order[preference=="second"]] += 1
            else:
                comparisons[dimension][preference] += 1
    summary = dict(source=study["source"], change=study["change"], study_sha256=fingerprint(study),
                   assigned=len(seats), returned=len(rows), excluded=excluded,
                   missing=sorted(seats.keys()-received), first_choice=results,
                   after_both=comparisons, needs_human_review=True)
    if notes:
        summary["recalls"] = recalls
    return summary


def report(root, folder, responses, notes):
    run = local(root, folder)
    study = read(run, "study.json")
    if study.get("run") != _revision(study):
        raise ValueError("study changed after preparation")
    for item in study["versions"].values():
        copy = local(run, "viewers/"+item["copy"])
        if not copy.is_file() or digest(copy) != item["sha256"]:
            raise ValueError("screening media no longer matches the original study")
    for seat in study["seats"]:
        page = local(run, "viewers/"+seat["seat"]+".html")
        if digest(page) != seat["page_sha256"]:
            raise ValueError("screening page changed")
    rows = [read(root, path) for path in responses]
    return summarize(study, rows, notes=notes)


def command(root, args):
    if args.mode == "pack":
        return pack(root, args.brief, args.slots, args.out)
    return report(root, args.folder, args.responses, args.notes)
