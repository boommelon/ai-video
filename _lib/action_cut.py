"""Frame-exact edit decisions for CFR footage at the output frame rate.

Durations, source offsets and cues are integer frame indices, starting at zero.
The renderer, sound editor, review sheets and delivery checks use the same map.
"""

from dataclasses import dataclass
from math import isfinite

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

    def __post_init__(self):
        if not self.name or not self.source:
            raise ValueError("a cue and a source are required")
        if (
            type(self.start) is not int
            or self.start < 0
            or type(self.count) is not int
            or self.count < 1
        ):
            raise ValueError(f"{self.name}: invalid frame range")
        if not isfinite(self.rate) or self.rate < MIN_PLAYBACK_RATE:
            raise ValueError(f"{self.name}: invalid playback rate")
        if self.freeze and self.rate != 1:
            raise ValueError(f"{self.name}: freeze cannot also change speed")

    def source_frame(self, offset):
        return self.start if self.freeze else self.start + round(offset * self.rate)


@dataclass(frozen=True)
class Cut:
    fps: int
    spans: tuple[Span, ...]

    def __post_init__(self):
        if type(self.fps) is not int or self.fps <= 0 or not self.spans:
            raise ValueError("expected positive integer fps and a non-empty edit")
        if len(self.cues) != len(self.spans):
            raise ValueError("duplicate cue")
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

    def summary(self):
        required = {}
        for span in self.spans:
            stop = span.source_frame(span.count - 1) + 1
            required[span.source] = max(required.get(span.source, 0), stop)
        return dict(
            fps=self.fps,
            frames=self.frames,
            cues=self.cues,
            anchors=self.anchors,
            minimum_frames=required,
        )
