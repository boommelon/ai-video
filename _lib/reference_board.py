"""Local, shot-specific reference sheets. Coordinates are half-open pixel boxes."""

import hashlib
import io
import math
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps


_ROLES = {"character": "角色", "prop": "道具", "place": "场景", "style": "仅参考画风"}
_INK = "#203549"
_PAPER = "#e4e9ed"


def _read(item, root, scale):
    if not isinstance(item, dict):
        raise ValueError("expected a reference object")
    key = item.get("id")
    if not isinstance(key, str) or not re.fullmatch("[A-Z]", key):
        raise ValueError("id must be one uppercase letter")
    role = item.get("role")
    desc = item.get("description")
    if not isinstance(role, str) or role not in _ROLES or not isinstance(desc, str) or not desc.strip():
        raise ValueError(f"{key}: expected a known role and a description")
    file = item.get("file")
    if not isinstance(file, str) or not file or Path(file).anchor or ".." in Path(file).parts:
        raise ValueError(f"{key}: expected a relative file within root")
    path = (root / file).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"{key}: missing file or outside root")
    data = path.read_bytes()
    try:
        with Image.open(io.BytesIO(data)) as src:
            # Pillow's PNG verify stops before the last chunk's CRC.
            if src.format == "PNG" and not data.endswith(bytes.fromhex("0000000049454e44ae426082")):
                raise ValueError(f"{key}: incomplete PNG")
            src.verify()
        with Image.open(io.BytesIO(data)) as src:
            if getattr(src, "n_frames", 1) != 1:
                raise ValueError(f"{key}: expected one still image")
            image = ImageOps.exif_transpose(src).convert("RGBA")
    except (OSError, SyntaxError) as exc:
        raise ValueError(f"{key}: corrupt or unsupported image") from exc
    alpha = image.getchannel("A")
    bounds = alpha.getbbox()
    if not bounds:
        raise ValueError(f"{key}: empty image")
    info = dict(id=key, role=role, description=" ".join(desc.split()), file=file,
                source_size=list(image.size), sha256=hashlib.sha256(data).hexdigest())
    if scale:
        height = item.get("height_m")
        if type(height) not in (float, int) or not math.isfinite(height) or height <= 0:
            raise ValueError(f"{key}: expected positive finite height_m")
        # Detect flat matting on opaque cutouts. Solid calibration swatches are valid.
        if alpha.getextrema() == (255, 255):
            rgb = image.convert("RGB")
            matte = Image.new("RGB", image.size, rgb.getpixel((0, 0)))
            content = ImageChops.difference(rgb, matte).getbbox()
            if content and ((content[0] > 0 and content[2] < image.width)
                            or (content[1] > 0 and content[3] < image.height)):
                bounds = content
        if bounds[1] or bounds[3] != image.height:
            raise ValueError(f"{key}: remove vertical padding before comparing heights")
        info["height_m"] = height
    return info, image


def _grid(images, width, height, gap, badge):
    # Compare all ordered row breaks (at most 32). Balance visible areas in log space.
    best_score = -math.inf
    for mask in range(1 << (len(images) - 1)):
        ends = [i + 1 for i in range(len(images) - 1) if mask & (1 << i)] + [len(images)]
        row_h = (height - gap) // len(ends)
        start, layout, score = 0, [], 0
        for row, end in enumerate(ends):
            col_w = (width - gap) // (end - start)
            for col, image in enumerate(images[start:end]):
                x, y = gap + col * col_w, gap + row * row_h
                cell = (x, y, x + col_w - gap, y + row_h - gap)
                w, h = col_w - 3 * gap - badge, row_h - 3 * gap
                if min(w, h) < 1 or h < badge:
                    score = -math.inf
                    break
                factor = min(w / image.width, h / image.height)
                iw, ih = round(image.width * factor), round(image.height * factor)
                if not iw or not ih:
                    score = -math.inf
                    break
                left = x + gap + badge + (w - iw) // 2
                top = y + gap + (h - ih) // 2
                layout.append((cell, (left, top, left + iw, top + ih), row + 1, col + 1))
                score += math.log(iw * ih)
            start = end
        if score > best_score:
            best_score, best = score, layout
    if best_score == -math.inf:
        raise ValueError("images do not fit this canvas")
    return best


def _label(draw, center, key, badge, font):
    x, y = center
    r = badge // 2
    draw.rounded_rectangle((x - r, y - r, x + r, y + r), radius=badge // 4, fill=_INK)
    draw.text(center, key, font=font, anchor="mm", fill="white")


def _board(canvas, entries, gap, badge, font):
    draw = ImageDraw.Draw(canvas)
    layout = _grid([im for _, im in entries], *canvas.size, gap, badge)
    for (info, _), (cell, box, row, col) in zip(entries, layout):
        x, y, right, bottom = cell
        draw.rounded_rectangle((x, y, right - 1, bottom - 1), radius=gap, fill="#f7f8fa")
        _label(draw, (x + badge // 2 + gap // 2, y + badge // 2 + gap // 2),
               info["id"], badge, font)
        info.update(box=list(box), position=f"第{row}行第{col}列")
    return {}


def _scale(canvas, entries, gap, badge, font):
    draw = ImageDraw.Draw(canvas)
    width, height = canvas.size
    metric = ImageFont.load_default(size=max(10, round(badge * .52)))
    labels = [f'{info["height_m"]:g} m' for info, _ in entries]
    minimum = [max(badge, math.ceil(metric.getlength(label))) for label in labels]
    heights = [info["height_m"] for info, _ in entries]
    tallest = max(heights)
    ratios = [h / tallest for h in heights]
    baseline = height - 3 * gap - 2 * badge
    available = width - (len(entries) + 1) * gap
    if baseline <= gap or sum(minimum) > available:
        raise ValueError("canvas too small for scale labels")

    def dimensions(peak):
        return [(round(peak * ratio * im.width / im.height), round(peak * ratio))
                for ratio, (_, im) in zip(ratios, entries)]

    # Solve for one shared scale including the minimum space needed by each label.
    low, high = 0, baseline - gap
    while low < high:
        mid = (low + high + 1) // 2
        used = sum(max(w, m) for (w, _), m in zip(dimensions(mid), minimum))
        if used <= available:
            low = mid
        else:
            high = mid - 1
    sizes = dimensions(low)
    if any(min(pair) < 1 for pair in sizes) or not math.isfinite(low / tallest):
        raise ValueError("scale cannot be represented at this resolution")
    slots = [max(w, m) for (w, _), m in zip(sizes, minimum)]
    left = gap + (available - sum(slots)) // 2
    baseline -= (baseline - gap - low) // 2
    draw.rectangle((gap, baseline, width - gap - 1, baseline + gap // 8), fill=_INK)
    for index, ((info, _), (w, h), slot) in enumerate(zip(entries, sizes, slots)):
        x = left + (slot - w) // 2
        center = left + slot // 2
        info.update(box=[x, baseline - h, x + w, baseline], position=f"左起第{index + 1}个")
        _label(draw, (center, baseline + gap + badge // 2), info["id"], badge, font)
        draw.text((center, baseline + gap + badge * 1.5), labels[index],
                  fill=_INK, anchor="mm", font=metric)
        left += slot + gap
    return dict(pixels_per_meter=low / tallest, baseline_y=baseline)


def _build(items, root, destination, size, scale):
    dest = Path(destination)
    if dest.suffix.lower() != ".png":
        raise ValueError("expected a .png destination")
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    if not isinstance(items, list) or not 1 <= len(items) <= 6:
        raise ValueError("expected 1 to 6 references")
    if len(size) != 2 or any(type(n) != int or n < 64 for n in size):
        raise ValueError("expected two integer dimensions of at least 64 pixels")
    root = Path(root).resolve(strict=True)
    entries = [_read(item, root, scale) for item in items]
    regions = [info for info, _ in entries]
    if len({r["id"] for r in regions}) != len(regions):
        raise ValueError("duplicate reference id")
    gap = max(3, round(min(size) / 60))
    badge = max(14, 3 * gap)
    font = ImageFont.load_default(size=round(badge * .63))
    canvas = Image.new("RGB", size, _PAPER)
    extra = (_scale if scale else _board)(canvas, entries, gap, badge, font)
    phrases = []
    for info, image in entries:
        x, y, right, bottom = info["box"]
        tile = image.resize((right - x, bottom - y), Image.Resampling.LANCZOS)
        canvas.paste(tile, (x, y), tile)
        phrase = f'{info["id"]}（{info["position"]}）{_ROLES[info["role"]]}「{info["description"]}」'
        if scale:
            phrase += f'，高{info["height_m"]}米'
        phrases.append(phrase)
    prefix = "同尺图，按图中相对高度保持比例。" if scale else "设定图，各格独立缩放。"
    prefix += "。".join(phrases) + "。不要画出标记、边框或排版。"
    output = io.BytesIO()
    canvas.save(output, format="PNG")
    with dest.open("xb") as handle:
        handle.write(output.getbuffer())
    return dict(kind="scale" if scale else "board", width=size[0], height=size[1],
                regions=regions, prompt_prefix=prefix, **extra)


def build_board(items, root, destination, *, size=(1600, 900)):
    """Fit each reference independently. Return a JSON-compatible shot manifest."""
    return _build(items, root, destination, size, False)


def build_scale(items, root, destination, *, size=(1600, 900)):
    """Compare whole, vertically tight subjects with explicit heights in meters."""
    return _build(items, root, destination, size, True)
