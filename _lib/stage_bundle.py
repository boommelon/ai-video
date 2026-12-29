"""Compile world tracks into a frame-indexed rehearsal bundle without rendering."""
from math import hypot

if __package__:
    from . import bend_path, gesture_timing, stage_camera, stage_pose, stage_witness
else:
    import bend_path, gesture_timing, stage_camera, stage_pose, stage_witness


class StagePlanError(ValueError):
    """No playable edit. The report includes the rejected views and rig diagnostics."""

    def __init__(self, report):
        self.report = report
        super().__init__(report["failure"])


def _guards(events, actors, n, manual):
    beats = list(manual)
    pins = {0, n - 1}
    for event in events:
        start, end = event["start"], event["end"]
        first, last = max(0, start - 1), min(n - 1, end)
        pins.update((first, start, end - 1, last))
        for wrist in (event["a"], event["b"]):
            size = actors[wrist.split(".")[0]]["size"]
            beats.append(dict(frame=start, before=start - first, after=last - start,
                              points=[wrist], radius=stage_pose.HAND * size))
    return beats, pins


def _pixel(point, camera, width, height):
    try:
        u, v, depth = stage_camera.project(point, camera, width / height)
    except ValueError:  # Validated by plan. An unguarded joint can be on the eye plane.
        return 0, 0, 0
    if depth <= 0:
        return 0, 0, 0
    # Keep edge crossings local for exposure scoring, then zero missing COCO points.
    visible = int(0 <= u < 1 and 0 <= v < 1)
    return min(1, max(0, u)) * width, min(1, max(0, v)) * height, visible


def _openpose(pixels, actors):
    people = []
    for index, name in enumerate(actors):
        values = []
        for joint in stage_pose.JOINTS:
            point = pixels[f"{name}.{joint}"]
            values.extend(point if point[2] else (0, 0, 0))
        values.extend([0] * 12)
        people.append(dict(person_id=[index], pose_keypoints_2d=values))
    return dict(version=1.3, people=people)


def _exposures(pixels, pins, drawings, max_hold):
    n = len(pixels)
    if type(max_hold) is not int or max_hold < 1:
        raise ValueError("max_hold must be a positive integer")
    if drawings is None:
        return list(range(n))
    names = tuple(pixels[0])
    tracks = [[v for k in names for v in row[k][:2]] for row in pixels]
    keys = gesture_timing.exposure_keys(tracks, drawings, pin=pins, max_hold=min(max_hold, n))
    return [a for a, b in zip(keys, keys[1:] + [n]) for _ in range(a, b)]


def _foley(events, contacts, frames, cameras, fps, aspect):
    cues = []
    for event, contact in zip(events, contacts, strict=True):
        t, kind = event["start"], event["kind"]
        if not t or kind == "miss":
            continue
        a, b = event["a"], event["b"]
        old, new = frames[t - 1], frames[t]
        velocity = [((x - x0) - (y - y0)) * fps
                    for x, x0, y, y0 in zip(new[a], old[a], new[b], old[b])]
        speed = hypot(*velocity)
        normal = contact["normal"]
        closing = min(speed, sum(v * d for v, d in zip(velocity, normal)))
        if kind == "slide":
            speed = hypot(*(v - closing * d for v, d in zip(velocity, normal)))
            closing = 0.
        elif closing <= 1e-9:
            continue
        elif kind == "handoff":
            # A soft prop tap. Never add energy to a slow exchange.
            kind, speed = "block", min(closing, .25)
            closing = speed
        if speed <= 1e-9:
            continue
        point = contact["samples"][0]["point"]
        u, _, _ = stage_camera.project(point, cameras[t], aspect)
        cues.append(dict(id=event["id"], kind=kind, material=event["material"],
                         frame=t, duration_frames=event["end"] - t, speed=speed,
                         normal_speed=closing, pan=max(-1., min(1., 2 * u - 1))))
    return sorted(cues, key=lambda cue: cue["frame"])


def compile_stage(scene, width, height, *, drawings=None, max_hold=3):
    """Compile a replay. At t use frames[exposure[t]], poses[t] and the shot at t.

    Person IDs follow scene actor order. Visibility is binary image inclusion.
    A camera conflict raises StagePlanError with the planner failure and rejections.
    """
    if any(type(x) is not int or x < 1 for x in (width, height)):
        raise ValueError("expected positive integer width and height")
    frames, before, contacts, limits, events, acting = stage_pose.solve(scene)
    actors = {k: dict(color=v["color"], size=v.get("size", 1.0))
              for k, v in scene["actors"].items()}
    fps = scene["fps"]
    arms = {}
    if scene.get("elbows", "authored") == "relax":
        arms = bend_path.relax(frames, actors, fps)
        bend_path.relax(before, actors, fps)
    elif scene.get("elbows", "authored") != "authored":
        raise ValueError("elbows must be authored or relax")
    options = dict(scene["directing"])
    beats, pins = _guards(events, actors, len(frames), options.pop("beats", ()))
    for f in scene.get("pins", []):
        if type(f) is not int or not 0 <= f < len(frames):
            raise ValueError("authored pose pin outside scene")
        pins.add(f)
    # A genuine 3D miss can still read as a hit in an end-on projection.
    # Protect each authored dodge, plus any explicitly requested lead-in.
    separations = list(options.pop("clearances", ()))
    for event in events:
        a,b = event["a"],event["b"]
        if acting and acting["event"] == event["id"]:
            pins.update([acting["peak"], *acting["ready"].values()])
            if empty := acting.get("empty_wrist"):
                prop = "prop."+event["id"]
                radius = stage_pose.HAND * actors[empty.split(".")[0]]["size"]
                beats.append(dict(frame=event["start"], after=event["end"]-event["start"],
                                  points=[prop], radius=event["width"]/2))
                # Show the empty hand clear of the prop once both have recovered.
                separations.append(dict(frame=max(acting["ready"].values()), a=empty, b=prop,
                                        ra=radius, rb=event["width"]/2))
            else:
                for name, ready in acting["ready"].items():
                    for f in (acting["peak"], ready):
                        beats.append(dict(frame=f, points=[name+".Hip"]))
        lead = event.get("show_approach", False)
        if type(lead) is not bool:
            raise ValueError("show_approach must be boolean")
        times = range(event["start"], event["end"]) if event["kind"] == "miss" else ()
        if lead and event["start"]:
            times = [event["start"]-1, *times]
        for t in times:
            separations.append(dict(frame=t,a=a,b=b,
                ra=stage_pose.HAND * actors[a.split(".")[0]]["size"],
                rb=stage_pose.HAND * actors[b.split(".")[0]]["size"]))
    options["clearances"] = separations
    witness = None
    if "witness" in scene:
        item = scene["witness"]
        witness = stage_witness.solve(dict(frames=frames, fps=fps, actors=actors), item)
        witness["width"] = item["width"]
        pins.update(witness["pins"])
        # Include the real tip in projection and allocation. Independent of the
        # masked contact passes, a held drawing holds the paper too.
        for f, strip in enumerate(witness["frames"]):
            frames[f]["prop.strip"] = strip["bottom"]
            frames[f]["prop.plumb"] = (item["top"][0], item["top"][1]-item["length"], item["top"][2])
        # A crossing needs an uncut common view of the hand and the reference
        # on BOTH sides of the boundary, not just a pin in the drawing list.
        for change in witness["crossings"]:
            wrist, t = change["wrist"], change["frame"]
            radius = item.get("radii", {}).get(wrist)
            if radius is None:
                radius = stage_pose.HAND * actors[wrist.split(".")[0]]["size"]
            beats.append(dict(frame=t,before=1,points=[wrist],radius=radius))
            beats.append(dict(frame=t,before=1,points=["prop.plumb","prop.strip"],radius=item["width"]/2))
        for hit in witness["hits"]:
            beats.append(dict(frame=hit["frame"], points=["prop.strip"], radius=item["width"]/2))
    result = stage_camera.plan(frames, scene["cameras"], width / height, beats=beats, **options)
    report = dict(contacts=contacts, elbows=arms, limits=limits, rejected=result["rejected"],
                  failure=result["failure"], beats=beats)
    plans = result["plans"]
    if not plans:
        raise StagePlanError(report)
    for beat in beats:
        pins.add(beat["frame"])
        pins.add(beat["frame"] - beat.get("before", 0))
    shots = plans[0]["shots"]
    alternative = plans[1]["shots"] if len(plans) > 1 else []
    cameras = []
    lengths = []
    for shot in shots:
        pins.update((shot["start"],shot["end"]-1))
        length = shot["end"] - shot["start"]
        lengths.append(length)
        cameras.extend([shot["camera"]] * length)
    pixels = [{k: _pixel(p, camera, width, height) for k, p in row.items()}
              for row, camera in zip(frames, cameras, strict=True)]
    exposure = _exposures(pixels, pins, drawings, max_hold)
    if drawings is not None:
        stage_pose.validate_misses(frames, events, actors, exposure)
        if acting:
            stage_pose.validate_release(frames, events, actors, exposure, acting)
    report["minimum_drawings"] = gesture_timing.minimum_drawings(len(frames),pins,max_hold)
    report.update(cost=plans[0]["cost"], alternative_cost=plans[1]["cost"] if alternative else None,
                  shot_frames=lengths, pins=sorted(pins), drawings=len(set(exposure)))
    return dict(fps=fps, width=width, height=height, actors=actors, actor_order=list(actors),
                **({"acting": acting} if acting else {}),
                events=events, witness=witness,
                frames=frames, before=before, shots=shots, exposure=exposure,
                foley=_foley(events, contacts, frames, cameras, fps, width / height),
                poses=[_openpose(pixels[i], actors) for i in exposure],
                report=report, alternative=alternative)
