"""Content-addressed, atomic checkpoints. Reuse images and motion as a pair."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory


def digest(path):
    import hashlib

    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def serialize(value):
    return json.dumps(
        value, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode()


class FrameCache:
    def __init__(self, root, recipe):
        self.folder = Path(root) / sha256(serialize(recipe)).hexdigest()
        self.folder.mkdir(exist_ok=True, parents=True)
        self.hits = 0

    def read(self, f):
        path = self.folder / f"{f}.frame"
        try:
            with path.open("rb") as stream:
                checksum = stream.readline(66)
                packet = stream.read()
            if checksum != sha256(packet).hexdigest().encode() + b"\n":
                return None
            header, image = packet.split(b"\n", 1)
            state = json.loads(header)
            if not image or not isinstance(state, dict) or state.get("f") != f:
                return None
        except (FileNotFoundError, ValueError):
            return None
        self.hits += 1
        return state, image

    def write(self, state, image):
        packet = serialize(state) + b"\n" + image
        with TemporaryDirectory(dir=self.folder) as tmp:
            stage = Path(tmp) / "frame"
            stage.write_bytes(sha256(packet).hexdigest().encode() + b"\n" + packet)
            stage.replace(self.folder / f"{state['f']}.frame")
