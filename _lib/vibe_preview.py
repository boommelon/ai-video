"""File-backed B-line preview state shared by the workflow and Studio.

A checkpoint can save rendering work. Only the assembled preview, verified
against today's inputs and the owner's review, can authorize promotion.
"""
from dataclasses import dataclass
from functools import cached_property
import hashlib
import json
from pathlib import Path
import re


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint(value) -> str:
    return hashlib.sha256(encoded(value)).hexdigest()


def review_binding(sha: str, manifest: str) -> dict:
    # Earlier writers inferred the manifest *when receiving* a reply. Such
    # a record cannot establish which revision the reviewer actually saw.
    return {"review_schema": "vibe-review/2", "preview_sha256": sha, "manifest_sha256": manifest}


def slug(value) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[a-z][a-z0-9-]{0,63}", value))


def _cache_record(path: Path) -> dict:
    """An interrupted or malformed cache is a miss. Never ignore broken inputs."""
    if _local_file(path):
        try:
            data = read(path)
        except ValueError:
            return {}
        if isinstance(data, dict):
            return data
    return {}


def _local_file(path: Path) -> bool:
    return (not path.parent.is_symlink() and not path.is_symlink()
            and path.is_file() and path.stat().st_size > 0)


def _matches(run: Path, record: dict, folder: str) -> bool:
    name = record.get("file")
    if not isinstance(name, str):
        return False
    relative = Path(name)
    if relative.parent != Path(folder) or relative.suffix != ".mp4":
        return False
    path = run / relative
    return _local_file(path) and record.get("sha256") == digest(path)


@dataclass(frozen=True)
class Shot:
    name: str
    source: str | None
    contract: str
    frames: int

    def matches(self, run: Path, record: dict) -> bool:
        return (self.source is not None and isinstance(record, dict)
                and record.get("source") == self.source
                and record.get("contract") == self.contract
                and record.get("frames") == self.frames
                and _matches(run, record, "shots"))


@dataclass
class PreviewPlan:
    run: Path
    selected: dict
    storyboard: dict
    previous: dict
    shots: dict[str, Shot]
    cached: dict[str, dict]

    @property
    def missing(self) -> list[str]:
        return [name for name, shot in self.shots.items() if shot.source is None]

    @property
    def pending(self) -> list[str]:
        return [name for name in self.shots if name not in self.cached]

    @property
    def frames(self) -> int:
        return sum(s.frames for s in self.shots.values())

    def manifest(self, shots: dict) -> dict:
        return {
            "revision": self.storyboard["revision"],
            "inputs_sha256": fingerprint([self.selected, self.storyboard]),
            "frames": self.frames,
            "shots": shots,
        }

    @cached_property
    def current(self) -> bool:
        return (not self.pending
                and all(self.previous.get(k) == v for k, v in self.manifest(self.cached).items())
                and _matches(self.run, self.previous, "renders"))

    def review_key(self) -> dict:
        # Same encoded bytes can result from different sources or revisions.
        # Exclude the last render's diagnostic "changed" list from the binding.
        return review_binding(self.previous["sha256"], fingerprint(self.manifest(self.cached)))

    def reviewed(self, review: dict) -> bool:
        return (self.current and isinstance(review, dict)
                and all(review.get(k) == v for k, v in self.review_key().items()))

    def approved(self, review: dict) -> bool:
        return (self.reviewed(review) and review.get("decision") == "pass"
                and review.get("reviewer") == self.selected.get("by") == "owner"
                and isinstance(review.get("note"), str) and bool(review["note"].strip()))


def inspect_run(run: Path) -> PreviewPlan:
    """Snapshot the current inputs. Inspect again after any render or user edit."""
    selected = read(run / "selected.json")
    doc = read(run / "storyboard.json")
    if any(doc.get(field) != selected["card"][field] for field in ("id", "theme")):
        raise ValueError("分镜与已选主题不符，请恢复原工程或另开 run")
    previous = _cache_record(run / "preview.json")
    prior = previous.get("shots")
    if not isinstance(prior, dict):
        prior = {}
    shots, cached = {}, {}
    for beat in doc["beats"]:
        name = beat["shot_id"]
        if not slug(name) or name in shots:
            raise ValueError("无效或重复的镜头 ID")
        entry = run / "src" / f"{name}.tsx"
        source = digest(entry) if _local_file(entry) else None
        frames = round((beat["end_s"] - beat["start_s"]) * 30)
        if frames <= 0:
            raise ValueError(f"{name} 镜头时长无效")
        shot = shots[name] = Shot(name, source, fingerprint(beat), frames)
        # A successful shot from a failed assembly is newer than preview.json.
        # Legacy projects have only the latter.
        checkpoint = _cache_record(run / "shots" / f"{name}.json")
        for record in (checkpoint, prior.get(name)):
            if shot.matches(run, record):
                cached[name] = record
                break
    if not shots:
        raise ValueError("缺少镜头")
    return PreviewPlan(run, selected, doc, previous, shots, cached)
