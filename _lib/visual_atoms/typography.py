"""Slot 3: Anti-Box Kinetic Typography Atoms (PIL high-DPI vector).

Bans centered semi-transparent frosted-glass text boxes. Instead provides:
  1. draw_behind_subject_giant : Monumental bleed typography stamped onto the background plane behind 3D actors
  2. draw_editorial_split_quote: Frameless Swiss/editorial asymmetric layout with solid ink highlight bar
  3. draw_rubber_stamp_seal    : Tactile tilted physical ink stamp slam with double frame & micro texture
"""
from __future__ import annotations

from typing import Any
from PIL import Image, ImageDraw


def draw_behind_subject_giant(
    base_rgb: Image.Image,
    *,
    text: str,
    cx: int,
    cy: int,
    font: Any,
    color: tuple[int, int, int, int],
) -> Image.Image:
    """Render oversized monumental display type directly onto the backdrop BEFORE 3D foreground occlusion."""
    ov = Image.new("RGBA", base_rgb.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((cx - tw // 2, cy - th // 2 - bb[1]), text, font=font, fill=color)
    return Image.alpha_composite(base_rgb.convert("RGBA"), ov).convert("RGB")


def draw_editorial_split_quote(
    draw: ImageDraw.ImageDraw,
    *,
    x_left: int,
    y_top: int,
    kicker: str,
    line1: str,
    line2_prefix: str,
    line2_highlight: str,
    line2_suffix: str,
    footnote: str,
    progress_1: float,
    progress_2: float,
    progress_3: float,
    fonts: dict[str, Any],
    ink_dark: tuple[int, int, int],
    ink_muted: tuple[int, int, int],
    highlight_bg: tuple[int, int, int],
    highlight_fg: tuple[int, int, int],
) -> None:
    """Frameless Swiss/editorial layout: crisp left-aligned poster hierarchy + solid highlight bar (zero box!)."""
    a1 = int(255 * max(0.0, min(1.0, progress_1)))
    a2 = int(255 * max(0.0, min(1.0, progress_2)))
    a3 = int(255 * max(0.0, min(1.0, progress_3)))

    if a1 > 4:
        # Short vertical accent tick + kicker (supports CJK cleanly via sans_xs)
        draw.rectangle([x_left, y_top + 4, x_left + 8, y_top + 32], fill=(*highlight_bg, a1))
        draw.text((x_left + 22, y_top + 2), kicker, font=fonts["sans_xs"], fill=(*ink_muted, a1))

        # Line 1: monumental dark serif, crisp & frameless
        y1 = y_top + 64
        draw.text((x_left, y1), line1, font=fonts["quote_xl"], fill=(*ink_dark, a1))

    if a2 > 4:
        # Line 2: split into prefix + solid highlight bar + suffix
        y2 = y_top + 164
        cur_x = x_left
        if line2_prefix:
            draw.text((cur_x, y2), line2_prefix, font=fonts["quote_xl"], fill=(*ink_dark, a2))
            bb = draw.textbbox((0, 0), line2_prefix, font=fonts["quote_xl"])
            cur_x += (bb[2] - bb[0]) + 10

        if line2_highlight:
            bbh = draw.textbbox((0, 0), line2_highlight, font=fonts["quote_xl"])
            hw, hh = bbh[2] - bbh[0], bbh[3] - bbh[1]
            # Wipe-in solid ink highlight bar behind the punch phrase!
            wipe_w = int((hw + 26) * max(0.0, min(1.0, progress_2)))
            draw.rectangle([cur_x - 8, y2 + 4, cur_x - 8 + wipe_w, y2 + hh + 24], fill=(*highlight_bg, a2))
            draw.text((cur_x + 5, y2), line2_highlight, font=fonts["quote_xl"], fill=(*highlight_fg, a2))
            cur_x += hw + 28

        if line2_suffix:
            draw.text((cur_x, y2), line2_suffix, font=fonts["quote_xl"], fill=(*ink_dark, a2))

    if a3 > 4:
        # Editorial thin structural rule + clean metric footnote (CJK-safe font!)
        y3 = y_top + 286
        draw.line([(x_left, y3), (x_left + 740, y3)], fill=(*ink_dark, int(a3 * 0.35)), width=2)
        draw.text((x_left, y3 + 22), footnote, font=fonts["sans_xs"], fill=(*ink_muted, a3))


def draw_rubber_stamp_seal(
    overlay: Image.Image,
    *,
    cx: int,
    cy: int,
    text: str,
    sub_code: str,
    angle_deg: float,
    slam_progress: float,
    font_main: Any,
    font_sub: Any,
    ink_rgb: tuple[int, int, int],
) -> None:
    """Physical tilted architectural/editorial ink stamp slamming onto paper."""
    if slam_progress <= 0.01:
        return
    p = max(0.0, min(1.0, slam_progress))
    # Overshoot slam scale: 1.85 -> 0.96 -> 1.00
    scale = 1.0 + 0.85 * ((1.0 - p) ** 3)
    alpha = int(235 * min(1.0, p * 2.2))

    w, h = 240, 122
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    col = (*ink_rgb, alpha)
    d.rectangle([4, 4, w - 5, h - 5], outline=col, width=5)
    d.rectangle([13, 13, w - 14, h - 14], outline=col, width=2)

    bb = d.textbbox((0, 0), text, font=font_main)
    tw = bb[2] - bb[0]
    d.text(((w - tw) // 2, 22), text, font=font_main, fill=col)

    bbs = d.textbbox((0, 0), sub_code, font=font_sub)
    sw = bbs[2] - bbs[0]
    d.text(((w - sw) // 2, 82), sub_code, font=font_sub, fill=col)

    if abs(scale - 1.0) > 0.01:
        nw, nh = max(10, int(w * scale)), max(10, int(h * scale))
        card = card.resize((nw, nh), Image.Resampling.LANCZOS)
    rot = card.rotate(angle_deg, expand=True, resample=Image.Resampling.BICUBIC)
    overlay.alpha_composite(rot, dest=(cx - rot.width // 2, cy - rot.height // 2))
