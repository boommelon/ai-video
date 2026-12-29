"""Place editorial frames in a longer take, then slip against real observations."""
from __future__ import annotations

import math


def _edges(request):
    roles = {ref["role"] for ref in request["references"]}
    return "first" in roles, "last" in roles


def _marks(request):
    length = request["duration_frames"]
    for event in request["shot"].get("local_events", []):
        frame = event.get("frame")
        if (not isinstance(event.get("name"), str) or not event["name"].strip()
                or type(frame) is not int or not 0 <= frame < length):
            raise ValueError(f"{request['shot_id']}: invalid local event")
        yield event


def validate_handles(handles):
    if (not isinstance(handles, list) or len(handles) != 2
            or any(type(v) is not int or v < 0 for v in handles)):
        raise ValueError("handles must be [minimum head frames, minimum tail frames]")


def capture_length(minimum, fps, durations, issues):
    """Shortest supported whole-frame duration covering a take or a sequence."""
    count = minimum
    if durations:
        options = [d * fps for d in durations]
        count = min((round(n) for n in options if math.isfinite(n)
                     and abs(round(n) - n) < 1e-6 and round(n) >= minimum), default=None)
        if count is None:
            issues.append(f"含前后余量至少需要 {minimum} 帧，可选 {sorted(durations)} 秒无法整帧覆盖，"
                          "请调整余量、拆镜或更换后端")
            return
    return count


def plan_capture(request, handles, durations, issues):
    """Only explicit handles opt in. All authored times in request remain edit-local."""
    head, tail = handles
    fps, length = request["fps"], request["duration_frames"]
    minimum = head + length + tail
    count = capture_length(minimum, fps, durations, issues)
    if count is None:
        return
    first, last = _edges(request)
    if (first and head) or (last and tail) or (first and last and count != length):
        issues.append("first / last 约束与入剪范围冲突，不能裁掉指定首尾帧")
        return
    # The free slack is shared unless a reference must survive on a physical edge.
    start = 0 if first else count - length if last else head + (count - minimum) // 2
    stop = start + length
    events = [dict(mark, frame=mark["frame"] + start) for mark in _marks(request)]
    overlays = [dict(layer, frame=layer["frame"] + start,
                     end_frame_exclusive=layer["end_frame_exclusive"] + start)
                for layer in request["overlays"] if type(layer.get("frame")) is int
                and type(layer.get("end_frame_exclusive")) is int]
    prompt = (f"原速连续拍摄 {count} 帧，{fps:g} fps。保留区间 [{start},{stop})，"
              f"前 {start} 帧自然进入，后 {count-stop} 帧延续动作。"
              "以下镜长和相对时间以保留区间第一帧为起点。"
              f"{request['prompt'] or ''}")
    request["capture"] = dict(duration_frames=count, duration_s=count/fps, start=start,
                              stop_exclusive=stop, events=events, overlays=overlays, prompt=prompt)


def trim(request, frames, start=None, matches=None):
    """Resolve one native-speed window. A timing conflict needs an edit, never a stretch."""
    capture = request.get("capture")
    if matches:
        if start is not None:
            raise ValueError("select --start or --match")
        marks = list(_marks(request))
        seen = set()
        for name, actual in matches:
            if name in seen:
                raise ValueError(f"duplicate observed mark: {name}")
            seen.add(name)
            planned = [m["frame"] for m in marks if m["name"] == name]
            if len(planned) != 1:
                raise ValueError(f"unknown or ambiguous event {name!r}, use --start after review")
            if type(actual) is not int or not 0 <= actual < frames:
                raise ValueError(f"{name}: expected observed source frame in [0,{frames})")
            offset = actual - planned[0]
            if start is not None and offset != start:
                raise ValueError(f"{name}: residual {offset-start:+d} frames, one slip cannot align these events")
            start = offset
    if start is None:
        start = capture["start"] if capture else 0
    if type(start) is not int:
        raise ValueError("expected integer source frame")
    stop = start + request["duration_frames"]
    if start < 0 or stop > frames:
        raise ValueError(f"short source: need [{start},{stop}), available [0,{frames})")
    first, last = _edges(request)
    if (first and start) or (last and stop != frames):
        raise ValueError("trim would discard pinned first / last reference")
    if request["overlays"] and start != (capture["start"] if capture else 0):
        raise ValueError("trim would move native overlays, reissue or move them to post_layers")
    return start, stop
