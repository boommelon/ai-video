"""Frame-exact edit decisions for CFR footage at the output frame rate.

Durations, source offsets and cues are integer frame indices, starting at zero.
The renderer, sound editor, review sheets and delivery checks use the same map.
"""

from bisect import bisect_right
from dataclasses import dataclass, replace
from itertools import pairwise
from math import ceil, isfinite, isqrt

if __package__:
    from .timeline_guard import MIN_PLAYBACK_RATE, TimelineGuard
else:
    from timeline_guard import MIN_PLAYBACK_RATE, TimelineGuard


@dataclass(frozen=True)
class Span:
    name: str
    source: str
    start: int
    count: int
    rate: float = 1.0
    freeze: bool = False
    transient: bool = False
    sampling: tuple[int, ...] | None = None

    def __post_init__(self):
        if not self.name or not self.source:
            raise ValueError("a cue and a source are required")
        if type(self.start) is not int or self.start < 0 or type(self.count) is not int or self.count < 1:
            raise ValueError(f"{self.name}: invalid frame range")
        if type(self.rate) not in (float, int) or not isfinite(self.rate) or self.rate < MIN_PLAYBACK_RATE:
            raise ValueError(f"{self.name}: invalid playback rate")
        if self.freeze and self.rate != 1:
            raise ValueError(f"{self.name}: freeze cannot also change speed")
        if self.sampling is not None:
            frames = self.sampling
            if (
                self.freeze
                or type(frames) is not tuple
                or len(frames) != self.count
                or any(type(k) is not int for k in frames)
                or frames[0] != self.start
                or frames[-1] != self.start + round((self.count - 1) * self.rate)
                or any(not 1 <= b - a <= ceil(self.rate) for a, b in pairwise(frames))
            ):
                raise ValueError(f"{self.name}: invalid retiming, keep endpoints and forward steps")

    def source_frame(self, offset):
        if self.sampling is not None:
            return self.sampling[offset]
        return self.start if self.freeze else self.start + round(offset * self.rate)

    def native_head(self, count):
        """Run the first count exposures at 1x, spreading the balance across the tail."""
        if self.freeze or type(count) is not int or not 1 <= count < self.count:
            raise ValueError(f"{self.name}: invalid real-time head")
        head = tuple(range(self.start, self.start + count))
        tail = self.count - count
        remaining = self.source_frame(self.count - 1) - head[-1]
        if not tail <= remaining <= tail * ceil(self.rate):
            raise ValueError(f"{self.name}: real-time head leaves no valid tail at this step limit")
        return replace(
            self,
            sampling=head + tuple(head[-1] + round(i * remaining / tail) for i in range(1, tail + 1)),
        )

    def preserve(self, poses):
        """Minimize squared displacement from this edit subject to all pins at once.

        At each exposure keep only the cheapest path to each reachable source frame.
        Never cross a required frame, skip more than the old maximum stride or move a
        cut point. This is intended for a single fast action shot, not a whole movie.
        """
        target = [self.source_frame(i) for i in range(self.count)]
        poses = tuple(poses)
        if any(type(k) is not int or not target[0] <= k <= target[-1] for k in poses):
            raise ValueError(f"{self.name}: pose outside the selected range")
        required = sorted(set(poses))
        if set(required).issubset(target):
            return self
        # Each interval between pins admits every integer step count from
        # ceil(distance / stride) through distance. Detect an impossible edit
        # before solving, even if individual pins would fit on their own.
        stride = ceil(self.rate)
        anchors = [self.start, *required, target[-1]]
        shortest = sum((b - a + stride - 1) // stride for a, b in pairwise(anchors))
        if shortest > self.count - 1:
            raise ValueError(f"{self.name}: cannot keep all poses without changing duration or step limit")

        # Positive costs make pruning exact. A single skipped frame in a long
        # shot should not require building the whole frame-by-frame cost table.
        budget = 1
        while True:
            path = self._fit(target, required, stride, budget)
            if path is not None:
                return replace(self, sampling=path)
            budget *= 4

    def _fit(self, target, required, stride, budget):
        last = target[-1]
        cost = {self.start: 0}
        parents = []
        for i, ideal in enumerate(target[1:], start=1):
            tail = self.count - 1 - i
            choices = {}
            for prev, score in cost.items():
                j = bisect_right(required, prev)
                limit = required[j] if j < len(required) else last
                radius = isqrt(budget - score)
                lo = max(prev + 1, last - stride * tail, ideal - radius)
                hi = min(prev + stride, limit, last - tail, ideal + radius)
                for k in range(lo, hi + 1):
                    candidate = (score + (k - ideal) ** 2, prev)
                    if k not in choices or candidate < choices[k]:
                        choices[k] = candidate
            if not choices:
                return None
            parents.append({k: v[1] for k, v in choices.items()})
            cost = {k: v[0] for k, v in choices.items()}
        path = [last]
        for layer in reversed(parents):
            path.append(layer[path[-1]])
        return tuple(reversed(path))


@dataclass(frozen=True)
class Cut:
    fps: int
    spans: tuple[Span, ...]

    def __post_init__(self):
        if type(self.fps) is not int or self.fps <= 0 or not self.spans:
            raise ValueError("expected positive integer fps and a non-empty edit")
        if len(self.cues) != len(self.spans):
            raise ValueError("duplicate cue")
        # The decoder keeps its cursor across a freeze or a change of speed.
        # The time guard intentionally splits those runs, so check their joins here.
        for left, right in pairwise(self.spans):
            if left.source == right.source and right.start < left.source_frame(left.count - 1):
                raise ValueError(f"{right.name}: backwards source frame {right.start} in {right.source}")
        self.trace().assert_valid()

    @property
    def frames(self):
        return sum(s.count for s in self.spans)

    @property
    def cues(self):
        result = {}
        frame = 0
        for span in self.spans:
            result[span.name] = frame
            frame += span.count
        return result

    def seconds(self, name):
        return self.cues[name] / self.fps

    @property
    def anchors(self):
        return [self.cues[s.name] for s in self.spans if s.transient]

    def samples(self):
        for span in self.spans:
            for offset in range(span.count):
                yield span, offset, span.source_frame(offset)

    def trace(self):
        guard = TimelineGuard(fps=self.fps)
        for i, (span, _, k) in enumerate(self.samples()):
            guard.record(
                i / self.fps,
                span.source,
                k / self.fps,
                is_still=span.freeze,
                intentional_freeze=span.freeze,
            )
        return guard

    def locate(self, source, frame):
        """Find all exposures of an annotated source pose, including impact holds."""
        if type(frame) is not int or frame < 0:
            raise ValueError("source frame must be a non-negative integer")
        positions = [
            i for i, (span, _, k) in enumerate(self.samples()) if span.source == source and k == frame
        ]
        if not positions:
            raise ValueError(f"{source} F{frame} is missing from the edit (trimmed, skipped or unknown)")
        return positions

    def rescue(self, poses):
        """Keep annotated (source, frame) pairs without extending a shot or its media."""
        by_span = {}
        for source, frame in poses:
            if type(frame) is not int or frame < 0:
                raise ValueError("source frame must be a non-negative integer")
            matches = [
                s
                for s in self.spans
                if s.source == source and s.start <= frame <= s.source_frame(s.count - 1)
            ]
            if len(matches) != 1:
                raise ValueError(f"{source} F{frame}: trimmed, unknown or ambiguous shot")
            by_span.setdefault(matches[0].name, set()).add(frame)
        return replace(
            self,
            spans=tuple(s.preserve(by_span[s.name]) if s.name in by_span else s for s in self.spans),
        )

    def summary(self):
        required = {}
        for span in self.spans:
            stop = span.source_frame(span.count - 1) + 1
            required[span.source] = max(required.get(span.source, 0), stop)
        return {
            "fps": self.fps,
            "frames": self.frames,
            "cues": self.cues,
            "anchors": self.anchors,
            "minimum_frames": required,
        }
