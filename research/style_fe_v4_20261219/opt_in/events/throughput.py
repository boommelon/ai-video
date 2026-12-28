"""Card 02 + 08. Unit batches, FIFO staging, completion candidates from box tails."""
from collections import Counter
import json
import argparse

from screen_trace import inspect_trace


def run(items, gates, scales, frames_per_step, fps):
    if not all(type(i) is int and i > 0 for i in (items,gates,scales,frames_per_step,fps)):
        raise ValueError("use positive integers")
    if items > 100 or max(gates,scales)>10 or not 4 <= frames_per_step <= 240:
        raise ValueError("short studies only: up to 100 items, 10 lanes, 4..240 frames per step")
    timeline = []
    tracks, rules = [], []
    admitted = finished = 0
    while finished < items:
        step = len(timeline)+1
        admitted = min(items, admitted+gates)
        done = min(admitted, finished+scales)
        for lane, i in enumerate(range(finished+1, done+1)):
            name = f"box-{i}"
            end = step*frames_per_step-1
            y = 4+lane*24
            tracks.append(dict(id=name,role="actor",
                               keys=[[end-3,40,y,16,16],[end,64,y,16,16]]))
            rules.append(dict(id=f"weighed-{i}",track=name,edge="left",at=64,
                              direction=1,kind="servo_microstep",gain=.15))
        finished = done
        timeline.append(dict(step=step,through_gate=admitted,waiting=admitted-finished,
                             before_gate=items-admitted,completed=finished))
    trace = dict(canvas=[96,24*scales],fps=fps,frames=frames_per_step*step,tracks=tracks,rules=rules)
    events = inspect_trace(trace)["events"]
    counts = Counter(e["frame"] for e in events)
    previous = 0
    for row in timeline:
        frame = row["step"]*frames_per_step-1
        if counts[frame] != row["completed"]-previous:
            raise ValueError("visual and accounting events disagree")
        previous = row["completed"]
    return dict(timeline=timeline, trace=trace, events=events)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("items","gates","scales","frames_per_step","fps"):
        p.add_argument("--"+arg.replace("_","-"),type=int,required=True,dest=arg)
    args = p.parse_args()
    print(json.dumps(run(**vars(args)),indent=2))
