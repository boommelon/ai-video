"""Deterministic post-composition on decoded PIL frames, independent of generation."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
from io import BytesIO
import math
from pathlib import Path
import re

from PIL import Image


@dataclass(frozen=True)
class _Layer:
    start: int
    stop: int
    offset: tuple[int, int]
    image: Image.Image


@dataclass(frozen=True)
class _Prepared:
    size: tuple[int, int]
    root: Path
    frames: int | None
    layers: tuple[_Layer, ...]


@lru_cache(maxsize=8)
def _decode(path, expected, version):
    # Fingerprint and decode the very same bytes. Replacing a file at the same
    # path invalidates the raw-list fast path even if its size didn't change.
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name}: sha256 mismatch")
    with Image.open(BytesIO(data)) as image:
        if image.mode != "RGBA" or getattr(image, "is_animated", False):
            raise ValueError(f"{path.name}: expected a single RGBA image")
        return image.copy()


def _load(root, name, expected):
    if not isinstance(name, str) or not name.strip() or Path(name).is_absolute():
        raise ValueError("expected project-relative image file")
    if not isinstance(expected, str) or not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("expected lowercase sha256")
    try:
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"missing or external layer file: {name}")
        s = path.stat()
        return _decode(path, expected, (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns))
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"cannot load layer {name}: {exc}") from exc


def _offset(center, extent, span):
    if type(center) not in (int, float) or not 0 <= center <= 1:
        raise ValueError("expected normalized center coordinates")
    lo = center * extent - span / 2
    if lo < -1e-8 or lo + span > extent + 1e-8:
        raise ValueError("layer outside frame; resize or reposition it")
    return math.floor(lo + .5)


def prepare(layers, root, size, frames=None):
    """Validate every layer up front and freeze its pixels for this render pass."""
    if not isinstance(layers, list):
        raise ValueError("expected ordered layer list")
    if not isinstance(size, (tuple, list)) or len(size) != 2 or any(type(v) is not int or v < 1 for v in size):
        raise ValueError("expected positive width and height")
    if frames is not None and (type(frames) is not int or frames < 1):
        raise ValueError("expected positive frame count")
    root = Path(root).resolve()
    prepared = []
    for i, item in enumerate(layers):
        if not isinstance(item, dict) or item.keys() != {"file", "sha256", "frame", "end_frame_exclusive", "x", "y"}:
            raise ValueError(f"layers[{i}]: expected file, sha256, frame, end_frame_exclusive, x, y")
        start, stop = item["frame"], item["end_frame_exclusive"]
        if (type(start) is not int or type(stop) is not int or not 0 <= start < stop
                or frames is not None and stop > frames):
            raise ValueError(f"layers[{i}]: invalid frame interval [{start}, {stop})")
        try:
            img = _load(root, item["file"], item["sha256"])
            xy = (_offset(item["x"], size[0], img.width), _offset(item["y"], size[1], img.height))
        except ValueError as exc:
            raise ValueError(f"layers[{i}]: {exc}") from exc
        prepared.append(_Layer(start, stop, xy, img))
    return _Prepared(tuple(size), root, frames, tuple(prepared))


def compose(base, layers, frame, root):
    """Return a fresh frame in the base mode. Later entries cover earlier ones."""
    if not isinstance(base, Image.Image) or base.mode not in ("RGB", "RGBA"):
        raise ValueError("expected decoded RGB or RGBA frame")
    prepared = layers if isinstance(layers, _Prepared) else prepare(layers, root, base.size)
    if base.size != prepared.size or Path(root).resolve() != prepared.root:
        raise ValueError("layer geometry or project changed")
    if type(frame) is not int or frame < 0 or prepared.frames is not None and frame >= prepared.frames:
        raise ValueError("frame outside prepared timeline")
    result = base.copy()
    for layer in prepared.layers:
        if layer.start <= frame < layer.stop:
            if result.mode == "RGBA":
                result.alpha_composite(layer.image, dest=layer.offset)
            else:
                result.paste(layer.image, layer.offset, layer.image)
    return result


def _anchors(layer, size, image, safe):
    """Offer the authored centre, its reflection and edge placements on the final canvas."""
    w,h = size
    dx,dy = image.width/2, image.height/2
    x,y = layer["x"]*w, layer["y"]*h
    left,top,right,bottom = safe
    centers = [(x,y), (x,h-y)]
    middle = (left+right)/2
    for cy in (bottom-dy,top+dy,(top+bottom)/2):
        centers.extend([(middle,cy),(left+dx,cy),(right-dx,cy)])
    boxes = {}
    for cx,cy in centers:
        a,b = math.floor(cx-dx+.5), math.floor(cy-dy+.5)
        boxes[(a,b,a+image.width,b+image.height)] = None
    return tuple(boxes)


def arrange(board, root, regions, plan):
    """Resolve author-selected plates once for the entire visibility interval."""
    if __package__:
        from .framing import source_edit
        from .screen_layout import Page, place_pages, project_regions
    else:
        from framing import source_edit
        from screen_layout import Page, place_pages, project_regions

    obstacles = project_regions(regions, plan=plan)
    w,h = plan["target"]
    safe = (math.ceil(w*.05), math.ceil(h*.04), math.floor(w*(.85 if w<h else .95)),
            math.floor(h*(.8 if w<h else .96)))

    def reserve(page, box):
        for frame in range(page.start, page.end):
            name = page.label
            while name in obstacles[frame]:
                name += "+"
            obstacles[frame][name] = box

    cursor, movable = 0, []
    for shot in board["shots"]:
        sid = shot["shot_id"]
        for i, layer in enumerate(shot["post_layers"]):
            image = _load(root, layer["file"], layer["sha256"])
            boxes = _anchors(layer, (w,h), image, safe)
            page = Page(f"plate {sid}/{i}", cursor+layer["frame"],
                        cursor+layer["end_frame_exclusive"], boxes, layer["sha256"])
            if layer.get("avoid"):
                movable.append((page, sid, str(i)))
            else:
                reserve(page, boxes[0])
        cursor += shot["duration_frames"]

    movable.sort(key=lambda row: row[0].start)
    picks = place_pages([page for page, _, _ in movable], obstacles, safe)
    placements = {}
    for (page, sid, index), pick in zip(movable, picks, strict=True):
        box = page.boxes[pick]
        reserve(page, box)
        x,y = (box[0]+box[2])/(2*w), (box[1]+box[3])/(2*h)
        placements.setdefault(sid, {})[index] = dict(x=x, y=y)
    return dict(placements=placements, obstacles=obstacles, fps=board["fps"], source_edit=source_edit(board),
                frame_count=cursor, cuts=regions["cuts"], target=[w,h])
