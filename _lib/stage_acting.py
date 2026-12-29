"""One event-relative interruption of sparse Stage goals, before limb IK."""
from math import cos, dist, hypot, isfinite, radians, sin

if __package__:
    from .gesture_timing import phase
else:
    from gesture_timing import phase


def _ease(t):
    return phase(min(1., max(0., t)), "smooth")


def _offset(p, delta, scale=1.):
    return tuple(x + scale*d for x, d in zip(p, delta, strict=True))


def _mix(a, b, t):
    return tuple(x + (y-x)*t for x, y in zip(a, b, strict=True))


def _plant(tracks, start, size):
    """Cancel travel from double support on the Stage rig's flat floor."""
    stance = tracks["stance"]
    if any(dist(p, stance[start]) > 1e-8 for p in stance[start+1:]):
        raise ValueError("plant requires a fixed stance from contact onward")
    for key in ("RAnkle", "LAnkle"):
        foot = tracks[key]
        # The shoe sole in stage_view.js is .075 rig metres below the ankle.
        if (abs(foot[start][1]/size - .075) > .01
                or any(dist(p, foot[start]) > 1e-8 for p in foot[max(0,start-1):start+2])):
            raise ValueError(f"plant requires stationary feet on the floor at contact ({key})")
    x, _, z = tracks["root"][start]
    for f in range(start+1, len(tracks["root"])):
        u, _, v = tracks["root"][f]
        for key in ("root", "LWrist", "RWrist"):
            tracks[key][f] = _offset(tracks[key][f], (x-u, 0., z-v))
        for key in ("RAnkle", "LAnkle"):
            tracks[key][f] = tracks[key][start]


class Performance:
    """Resolve a single choice against the actual contact on this clock."""

    def __init__(self, scene):
        spec = scene["acting"]
        if not isinstance(spec, dict) or not isinstance(spec.get("event"), str) or not spec["event"]:
            raise ValueError("acting requires an event id")
        matches = [e for e in scene["events"] if e["id"] == spec["event"]]
        if len(matches) != 1:
            raise ValueError(f"acting needs one matching contact for {spec['event']!r}")
        event = matches[0]
        kind = event["kind"]
        self.exchange = kind == "handoff"
        if self.exchange and "witness" in scene and event["id"] in ("strip", "plumb"):
            raise ValueError("handoff id collides with a witness track")
        self.choice = spec.get("choice")
        choices = ("accept", "refuse") if self.exchange else ("resist", "yield")
        if kind not in ("hit", "block", "slide", "handoff") or self.choice not in choices:
            raise ValueError(f"invalid acting choice for {kind} contact")
        fields = {"event", "choice", "reaction", "recover", "partner_recover",
                  "wait" if self.exchange else "plant"}
        if extra := spec.keys() - fields:
            raise ValueError(f"unknown acting fields {sorted(extra)}")
        self.plant = spec.get("plant", False)
        if type(self.plant) is not bool:
            raise ValueError("plant must be boolean")
        n, fps = scene["frames"], scene["fps"]
        self.start, end = event["start"], event["end"]
        if (type(self.start) is not int or type(end) is not int
                or not 0 <= self.start < end <= n):
            raise ValueError("acting needs a contact inside the clip")

        def count(key, default, minimum=1):
            value = spec.get(key, default)
            if type(value) is not int or value < minimum:
                raise ValueError(f"acting {key} must be an integer >= {minimum}")
            return value

        self.end = end + count("wait", 0, 0)
        self.peak = self.start + count("reaction", max(1, round(fps/6)))
        self.release = max(self.end-1, self.peak)
        self.ready = {}
        self.free = {}
        for side, key in (("a", "partner_recover"), ("b", "recover")):
            if not isinstance(event.get(side), str):
                raise ValueError(f"acting requires a wrist at {side}")
            name, _, wrist = event[side].partition(".")
            if name not in scene["actors"] or wrist not in ("LWrist", "RWrist") or name in self.free:
                raise ValueError("acting requires wrists of two different actors")
            self.free[name] = "RWrist" if wrist == "LWrist" else "LWrist"
            self.ready[name] = self.release + count(key, max(2, round(fps/3)), 2)
        if max(self.ready.values()) >= n:
            raise ValueError("acting recovery exceeds clip, shorten reaction, wait or recovery")
        if self.exchange and self.peak >= self.end:
            raise ValueError("handoff reaction must peak during shared contact")
        self.receiver = event["b"].split(".")[0]
        axis = event["normal"]
        if (not isinstance(axis, (list, tuple)) or len(axis) != 3
                or not all(type(v) in (int, float) and isfinite(v) for v in axis)):
            raise ValueError("acting needs a finite contact normal")
        length = hypot(*axis)
        if not length or not isfinite(length):
            raise ValueError("acting needs a nonzero contact normal")
        self.axis = tuple(x/length for x in axis)
        self.event = dict(event, end=self.end)
        self.info = dict(event=event["id"], choice=self.choice, start=self.start,
                         peak=self.peak, end=self.end, ready=self.ready, plant=self.plant)
        if self.exchange:
            transfer = self.end if self.choice == "accept" else None
            self.event["transfer"] = self.info["transfer"] = transfer
            self.info["empty_wrist"] = event["b"] if transfer is None else event["a"]

    def affected(self, name, f):
        # Both the starting gesture and the pose we rejoin must be reachable.
        return name in self.ready and self.start <= f and (
            f <= self.ready[name] or (self.plant and name == self.receiver))

    def weight(self, f, name):
        rise = _ease((f-self.start)/(self.peak-self.start))
        fall = _ease((f-self.release)/(self.ready[name]-self.release))
        return rise * (1-fall)

    def apply(self, name, tracks, size):
        if name not in self.free:
            return
        receiver = name == self.receiver
        if receiver and self.plant:
            _plant(tracks, self.start, size)
        free = self.free[name]
        # Hold the interrupted gesture at its original offset from the hips.
        parked = _offset(tracks[free][self.start], tracks["root"][self.start], -1)
        # Authored offsets in rig metres and degrees, scaled by the response envelope.
        if self.exchange:
            travel, dip, lean = 0., .018, 0.
        elif self.choice == "yield":
            travel, dip, lean = (.085, .045, 6) if receiver else (.035, .015, 3)
        else:
            travel, dip, lean = (-.045, .055, -5) if receiver else (-.065, .025, -4)
        delta = _offset((0., -dip, 0.), self.axis, travel)
        for f in range(self.start+1, self.ready[name]):
            w = self.weight(f, name)
            root = tracks["root"][f]
            tracks[free][f] = _mix(tracks[free][f], _offset(root, parked), w)
            for key in ("root", "LWrist", "RWrist"):
                tracks[key][f] = _offset(tracks[key][f], delta, size*w)
            if lean:
                # Project the horizontal contact direction onto local forward and left.
                yaw, pitch, roll = tracks["body"][f]
                c, s = cos(radians(yaw)), sin(radians(yaw))
                x, _, z = self.axis
                tracks["body"][f] = (yaw, pitch + lean*w*(s*x+c*z), roll - lean*w*(c*x-s*z))

    def trial(self, points):
        """Both grips try the load before it travels to the chosen side."""
        draw = .045 if self.choice == "accept" else -.065
        for f in range(self.start+1, self.end):
            lift = _ease((f-self.start)/(self.peak-self.start))
            pull = _ease((f-self.peak)/max(1, self.end-1-self.peak))
            points[f] = _offset(_offset(points[f], (0., .045*lift, 0.)), self.axis, draw*pull)
        # Keep the exported targets in agreement with the solver's shift report.
        self.event["point"] = [[f, points[f]] for f in range(self.start, self.end)]

    def separate(self, wrist, f, last, goal, size):
        """Ease out of the solved grip. The empty hand draws back and drops."""
        name = wrist.split(".")[0]
        t = (f-self.end+1)/(self.ready[name]-self.end+1)
        p = _mix(last, goal, _ease(t))
        if wrist == self.info["empty_wrist"]:
            away = .085 if name == self.receiver else -.085
            p = _offset(p, _offset((0., -.095, 0.), self.axis, away), 16*t*t*(1-t)**2*size)
        return p
