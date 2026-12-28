"""Bind one completed render to its actual samples, inputs, proofs and deliverables."""

from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from action_cut import Cut
from canvas_audio import SR
from canvas_delivery import verify_pair
from media_tools import stage_outputs
from scipy.io import wavfile
from vibe_preview import digest, encoded, fingerprint, read

PLATES = (Path("art/s4_start.png"), Path("art/s4_hood.png"))


def source_path(source):
    return Path("raw") / f"{source}.mp4"


def proof_dir(cut):
    return Path("proof/study" if any(s.source == "hood_study" for s in cut.spans) else "proof")


def source_hashes(cut):
    paths = []
    for source in cut.summary()["minimum_frames"]:
        if source == "hood_study":
            paths.extend(PLATES)
        elif source != "black":
            paths.append(source_path(source))
    return {p.as_posix(): digest(p) for p in paths}


def check_mix(cut, mix):
    # The shared exporter can trim an overlong track. These edits
    # require an already timed mix so a missing ending cannot turn into silence.
    rate, audio = wavfile.read(mix)
    expected = round(cut.frames * SR / cut.fps)
    if rate != SR or audio.shape != (expected, 2):
        raise ValueError(f"expected {expected} stereo samples at {SR} Hz, got {audio.shape} at {rate} Hz")


@dataclass(frozen=True)
class Receipt:
    cut: Cut
    contact: tuple[float, float] | list[float]
    clean: bool
    prefix: str
    folder: Path
    mix: Path
    _proof: Path | None = None

    @property
    def proof(self):
        return self._proof or proof_dir(self.cut)

    @property
    def path(self):
        return self.proof / f"{self.prefix}receipt.json"

    @property
    def pair(self):
        return [self.folder / f"{self.prefix}{key}.mp4" for key in ("master", "preview")]

    def edit(self):
        # Different rescues can share the same output prefix, anchors and lengths.
        samples = [[s.name, s.source, offset, k] for s, offset, k in self.cut.samples()]
        return {
            "samples_sha256": fingerprint(samples),
            "fps": self.cut.fps,
            "contact": list(self.contact),
            "clean_impact": self.clean,
            "anchors": self.cut.anchors,
        }

    @property
    def outputs(self):
        names = (
            "events.json",
            "timeline.json",
            "trace.json",
            "levels.json",
            "final.mp3",
            "final_sheet.jpg",
            "impact_zoom.jpg",
        )
        return self.pair + [self.proof / (self.prefix + name) for name in names]

    @contextmanager
    def stage(self, inputs):
        """Keep the media, proofs and receipt private until the entire edit passes."""
        if self.prefix and Path(self.prefix).name != self.prefix:
            raise ValueError("invalid cut prefix")
        targets = [*self.outputs, self.path]  # Publish the receipt last.
        sources = {self.mix.resolve(), *(Path(name).resolve() for name in inputs)}
        if any(path.resolve() in sources for path in targets):
            raise ValueError("cut outputs overlap inputs")
        with stage_outputs(targets, replace=True) as staged:
            yield replace(self, folder=staged[self.pair[0]].parent, _proof=staged[self.path].parent)

    def files(self):
        return {p.name: digest(p) for p in self.outputs}

    def seal(self, inputs, mix_hash, rows):
        files = self.files()
        for path in self.pair:
            row = rows[str(path)]
            if row["sha256"] != files[path.name] or row["reference_sha256"] != mix_hash:
                raise ValueError("export changed after verification")
        if inputs != source_hashes(self.cut) or mix_hash != digest(self.mix):
            raise ValueError("source or mix changed during render")
        doc = {"edit": self.edit(), "sources": inputs, "mix_sha256": mix_hash, "files": files}
        # The receipt is the last commit point. An interrupted replacement will
        # not match an earlier receipt if even one deliverable has changed.
        with TemporaryDirectory(dir=self.path.parent) as tmp:
            staged = Path(tmp) / self.path.name
            staged.write_bytes(encoded(doc))
            staged.replace(self.path)

    def verify(self):
        if not self.path.is_file():
            raise ValueError(f"missing {self.path}, render this version first")
        saved = read(self.path)
        if not isinstance(saved, dict) or saved.get("edit") != self.edit():
            raise ValueError("different edit, contact or impact treatment")
        if saved.get("sources") != source_hashes(self.cut) or saved.get("mix_sha256") != digest(self.mix):
            raise ValueError("source or mix changed since render")
        if saved.get("files") != self.files():
            raise ValueError("master, preview or proof changed since render")
        check_mix(self.cut, self.mix)
        rows = verify_pair(
            *self.pair,
            self.cut.frames,
            self.cut.fps,
            times=[f / self.cut.fps for f in self.cut.anchors],
            reference=self.mix,
        )
        for path in self.pair:
            row = rows[path]
            if row["sha256"] != saved["files"][path.name] or row["reference_sha256"] != saved["mix_sha256"]:
                raise ValueError("output or reference changed during verification")
        return {"receipt": str(self.path), "verified": True, "frames": self.cut.frames}
