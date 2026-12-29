"""Stream locked native-frame ranges into one silent, staged MP4 picture master."""
from __future__ import annotations

import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryFile

from PIL import Image

if __package__:
    from .action_select_media import count_frames
    from .camera_engine import frames_at_rate
    from .media_tools import find_ffmpeg
    from .production_layers import compose, prepare
    from .vibe_preview import digest
else:
    from action_select_media import count_frames
    from camera_engine import frames_at_rate
    from media_tools import find_ffmpeg
    from production_layers import compose, prepare
    from vibe_preview import digest


def _windows(plan, size):
    """Freeze inverse pixel-edge coordinates for the complete presentation timeline."""
    if not isinstance(plan, dict) or plan.get('ok') is not True or plan.get('errors'):
        raise ValueError('expected a successful framing plan')
    for key in ('source', 'target'):
        pair = plan.get(key)
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(type(d) is not int or d < 1 for d in pair)):
            raise ValueError(f'invalid framing {key} dimensions')
    if tuple(plan['target']) != size:
        raise ValueError('framing target must equal output size')
    source = tuple(plan['source'])
    if not isinstance(plan.get('views'), list):
        raise ValueError('expected framing views')
    boxes = []
    for f, view in enumerate(plan['views']):
        if not isinstance(view, dict) or any(
            type(view.get(k)) not in (int, float) or not math.isfinite(view[k])
            for k in ('cx', 'cy', 'z')
        ) or view['z'] <= 0:
            raise ValueError(f'F{f}: invalid framing view')
        cx, cy, z = view['cx'], view['cy'], view['z']
        dx, dy = size[0] / 2 / z, size[1] / 2 / z
        box = (cx-dx, cy-dy, cx+dx, cy+dy)
        if not all(map(math.isfinite, box)) or any(
            max(box[k], 0) >= min(box[k+2], source[k]) for k in (0, 1)
        ):
            raise ValueError(f'F{f}: framing view misses source')
        boxes.append(box)
    return source, boxes


def _project(image, size, box):
    # Pillow's Lanczos resize accepts fractional boxes wholly inside the image.
    x0, y0, x1, y1 = box
    if x0 >= 0 and y0 >= 0 and x1 <= image.width and y1 <= image.height:
        return image.resize(size, Image.Resampling.LANCZOS, box=box)

    # An out-of-bounds window needs a matte. Prefilter shrinking images to
    # prevent aliasing, then use the exact fractional window on that raster.
    # Never allocate a padded canvas the size of a zoomed-out source window.
    if x1-x0 > size[0]:
        w = max(1, math.ceil(image.width * size[0] / (x1-x0)))
        h = max(1, math.ceil(image.height * size[1] / (y1-y0)))
        sx, sy = w / image.width, h / image.height
        image = image.resize((w, h), Image.Resampling.LANCZOS)
        box = (x0*sx, y0*sy, x1*sx, y1*sy)
    return image.transform(size, Image.Transform.EXTENT, box,
                           Image.Resampling.BICUBIC, fillcolor='black')


def _check(board, root, size, framing):
    fps, aspect = board.get('fps'), board.get('aspect_ratio')
    if type(fps) not in (int, float) or not math.isfinite(fps) or fps <= 0:
        raise ValueError('expected positive fps')
    if not isinstance(aspect, str) or not re.fullmatch(r'[1-9]\d*:[1-9]\d*', aspect):
        raise ValueError('expected aspect_ratio W:H')
    aw, ah = map(int, aspect.split(':'))
    if len(size) != 2 or any(type(n) is not int or n < 2 or n % 2 for n in size):
        raise ValueError('expected even output size')
    source, boxes = (size, None) if framing is None else _windows(framing, size)
    if source[0] * ah != source[1] * aw:
        if framing is not None:
            raise ValueError('framing source must match board aspect_ratio')
        raise ValueError('expected even output size matching aspect_ratio')
    shots = board.get('shots')
    if not isinstance(shots, list) or not shots:
        raise ValueError('expected non-empty shots')
    checked, ids, ranges = {}, set(), []
    for shot in shots:
        if not isinstance(shot, dict):
            raise ValueError('expected shot object')
        sid, name = shot.get('shot_id'), shot.get('src_clip')
        if not isinstance(sid, str) or not sid.strip() or sid in ids:
            raise ValueError('expected unique shot_id')
        ids.add(sid)
        if not isinstance(name, str) or not name.strip() or Path(name).is_absolute():
            raise ValueError(f'{sid}: expected project-relative src_clip')
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f'{sid}: missing or external src_clip')
        start, length = shot.get('src_start_frame'), shot.get('duration_frames')
        if type(start) is not int or start < 0 or type(length) is not int or length <= 0:
            raise ValueError(f'{sid}: invalid native frame range')
        if path not in checked:
            actual = digest(path)
            if actual != shot.get('src_clip_id'):
                raise ValueError(f'{sid}: src_clip_id mismatch')
            available = (count_frames(path, fps, aspect) if boxes is None else
                         count_frames(path, fps, aspect, size=source))
            checked[path] = (actual, available)
        version, available = checked[path]
        if version != shot.get('src_clip_id'):
            raise ValueError(f'{sid}: src_clip_id mismatch')
        if start + length > available:
            raise ValueError(f'{sid}: source ends at {available}, need [{start}, {start+length})')
        layers = shot.get('post_layers', [])
        # Check late overlays before opening the encoder. Do not retain all decoded images.
        if layers != []:
            if not isinstance(layers, list) or not all(isinstance(item,dict) for item in layers):
                raise ValueError(f"{sid}: expected a list of post layers")
            if any(item.get("avoid") for item in layers):
                positions = (framing or {}).get("screen", {}).get("placements", {}).get(sid, {})
                layers = [dict(item) for item in layers]
                for index, layer in enumerate(layers):
                    if layer.pop("avoid", False):
                        if str(index) not in positions:
                            raise ValueError(f"{sid}: missing post-layer placement")
                        layer.update(positions[str(index)])
            prepare(layers, root, size, frames=length)
        ranges.append((sid, path, start, length, layers))
    if boxes is not None and len(boxes) != sum(item[3] for item in ranges):
        raise ValueError('framing views must match the assembled frame count')
    return checked, ranges, source, boxes


def _stream(output, ranges, root, size, fps, source, boxes):
    offset = 0
    for sid, path, start, length, layers in ranges:
        prepared = prepare(layers, root, size, frames=length) if layers else None
        with frames_at_rate(path, source, fps, count=length, native_start=start) as read:
            for f in range(length):
                base = read()
                if base is None:
                    raise ValueError(f'{sid}: missing source frame {start+f}')
                if boxes is not None:
                    base = _project(base, size, boxes[offset+f])
                image = compose(base, prepared, f, root) if prepared else base
                output.write(image.tobytes())
            if read() is not None:
                raise ValueError(f'{sid}: decoder returned extra frames')
        offset += length


def render_picture(board, root: Path, dest: Path, size: tuple[int,int], *, framing=None) -> int:
    """Apply optional full-timeline framing before local overlays. Caller owns staging."""
    root, dest, size = Path(root).resolve(), Path(dest).absolute(), tuple(size)
    if dest.exists() or dest.is_symlink():
        raise ValueError('expected unused staged output')
    checked, ranges, source, boxes = _check(board, root, size, framing)
    fps = board['fps']
    command = [
        find_ffmpeg(), '-nostdin', '-v', 'error', '-xerror', '-n', '-filter_threads', '1',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{size[0]}x{size[1]}',
        '-framerate', str(fps), '-i', 'pipe:0', '-map', '0:v:0', '-an',
        '-fps_mode', 'passthrough', '-c:v', 'libx264', '-threads', '1', '-preset', 'veryfast',
        '-crf', '15', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-f', 'mp4', str(dest),
    ]
    with TemporaryFile() as errors:
        try:
            with subprocess.Popen(command, stdin=subprocess.PIPE, stderr=errors) as encoder:
                _stream(encoder.stdin, ranges, root, size, fps, source, boxes)
        except BrokenPipeError as exc:
            errors.seek(0)
            raise ValueError(errors.read()[-800:].decode(errors='replace') or 'picture encode failed') from exc
        if encoder.returncode:
            errors.seek(0)
            raise ValueError(errors.read()[-800:].decode(errors='replace') or 'picture encode failed')
    count = (count_frames(dest, fps, board['aspect_ratio']) if boxes is None else
             count_frames(dest, fps, f'{size[0]}:{size[1]}', size=size))
    if count != sum(item[3] for item in ranges):
        raise ValueError('assembled picture frame count mismatch')
    for path,(version,_) in checked.items():
        if not path.is_file() or digest(path) != version:
            raise ValueError(f'{path.name}: source changed during assembly')
    return count
