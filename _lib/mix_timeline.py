"""Keep authored picture edits separate from replaceable mix metadata."""
import hashlib
import json
import math
import wave


class PictureEdit:
    def __init__(self, path, previous, *, linked=False):
        self.path = path
        self.raw = path.read_bytes() if path.is_file() else None
        self.edit = None
        if self.raw is None:
            return
        doc = json.loads(self.raw)
        if not isinstance(doc, dict):
            raise ValueError("expected a timeline object")
        owned = previous.get("timeline_sha") == hashlib.sha256(self.raw).hexdigest()
        if linked or previous.get("keep_edit") or not owned or doc.keys() & {
                "shots", "cuts", "events", "durationFrames", "total_frames", "audio_plan"}:
            self.edit = doc or None

    def check_unchanged(self):
        if self.raw != (self.path.read_bytes() if self.path.is_file() else None):
            raise RuntimeError("Timeline changed during mixing. Retry with the new edit.")

    def attach(self, mix, wav, *, edit_frames=None):
        if self.edit is None:
            return mix
        doc = self.edit
        for field in ("fps", "width", "height"):
            if field in doc and doc[field] != mix[field]:
                raise ValueError(f"Timeline {field} conflicts with the episode")
        fps = mix["fps"]
        if type(fps) is not int or fps <= 0:
            raise ValueError("invalid mix fps")
        frames = math.floor(mix["durationSec"] * fps + .5)
        clocks = [doc[k] for k in ("durationFrames", "total_frames") if k in doc]
        if edit_frames is not None:
            clocks.append(edit_frames)
        for key in ("durationSec", "total_duration_s"):
            if key in doc:
                clocks.append(math.floor(doc[key] * fps + .5))
        if not clocks or any(type(n) is not int or n != frames or n < 1 for n in clocks):
            raise ValueError("Timeline and mix must have the same frame count")
        with wave.open(str(wav), "rb") as audio:
            if audio.getnframes() * fps < frames * audio.getframerate():
                raise ValueError("Mix is shorter than the edited picture")
        merged = {**mix, **doc}
        for field in ("segments", "beats", "cues"):
            if mix[field] and doc.get(field) and mix[field] != doc[field]:
                raise ValueError(f"Mix would replace edited {field}. Reconcile the timeline first.")
            if mix[field]:
                merged[field] = mix[field]
        if not doc.get("segments") and "segments" not in doc and doc.get("beats") and not mix["segments"]:
            # Preserve the original storyboard schema, which has no segment track.
            merged.pop("segments", None)
        for key in ("audioFile", "hasAudio", "lufs"):
            merged[key] = mix[key]
        return merged
