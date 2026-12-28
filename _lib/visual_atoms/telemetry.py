"""Slot 2: Non-Pill Telemetry & Architectural Annotation Atoms (PIL high-DPI vector).

Bans generic rounded status pills with glowing dots. Instead provides:
  1. draw_swiss_hairline_header : Single crisp horizontal rule + frameless index label + giant tabular readout
  2. draw_arch_leader_callout   : 45-degree architectural drafting leader line + precision crosshair + frameless label
  3. draw_film_edge_code        : Vertical 35mm / CAD margin registration code along left edge
"""
from __future__ import annotations

from typing import Any
from PIL import Image, ImageDraw


def draw_swiss_hairline_header(
    draw: ImageDraw.ImageDraw,
    *,
    x0: int,
    x1: int,
    y_top: int,
    index_code: str,
    title_label: str,
    sub_label: str,
    metric_value: str,
    metric_unit: str,
    strike_old_value: str | None,
    fonts: dict[str, Any],
    ink_primary: tuple[int, int, int, int],
    ink_muted: tuple[int, int, int, int],
    ink_accent: tuple[int, int, int, int],
) -> None:
    """Swiss International Style frameless header: zero rounded boxes, zero dots, razor-clean typography."""
    # Top structural rule (2px) + thin bottom hairline (1px)
    draw.line([(x0, y_top), (x1, y_top)], fill=ink_primary, width=3)
    draw.line([(x0, y_top + 116), (x1, y_top + 116)], fill=ink_muted, width=1)

    # Left column: sharp index + bold Chinese label + micro sub-label
    draw.text((x0, y_top + 14), index_code, font=fonts["mono_sm"], fill=ink_accent)
    draw.text((x0, y_top + 44), title_label, font=fonts["sans_md"], fill=ink_primary)
    if sub_label:
        draw.text((x0, y_top + 86), sub_label, font=fonts["sans_xs"], fill=ink_muted)

    # Right column: giant frameless tabular readout (right-aligned to x1, well inside safe zone!)
    bb_val = draw.textbbox((0, 0), metric_value, font=fonts["score_xl"])
    vw = bb_val[2] - bb_val[0]
    vx = x1 - vw
    draw.text((vx, y_top + 18), metric_value, font=fonts["score_xl"], fill=ink_accent)

    # Unit tag neatly above/beside metric
    bb_u = draw.textbbox((0, 0), metric_unit, font=fonts["mono_xs"])
    uw = bb_u[2] - bb_u[0]
    draw.text((x1 - uw, y_top + 92), metric_unit, font=fonts["mono_xs"], fill=ink_muted)

    # Optional struck-through old benchmark next to readout (e.g. ~~8.3~~ -> 672.6)
    if strike_old_value:
        bb_o = draw.textbbox((0, 0), strike_old_value, font=fonts["mono_sm"])
        ow = bb_o[2] - bb_o[0]
        ox = vx - ow - 22
        oy = y_top + 56
        draw.text((ox, oy), strike_old_value, font=fonts["mono_sm"], fill=ink_muted)
        draw.line([(ox - 4, oy + 14), (ox + ow + 4, oy + 10)], fill=ink_accent, width=3)


def draw_arch_leader_callout(
    draw: ImageDraw.ImageDraw,
    *,
    anchor_x: float,
    anchor_y: float,
    elbow_dx: int,
    elbow_dy: int,
    shelf_len: int,
    text_top: str,
    text_sub: str,
    fonts: dict[str, Any],
    line_col: tuple[int, int, int, int],
    text_col: tuple[int, int, int, int],
    accent_col: tuple[int, int, int, int],
) -> None:
    """45-degree architectural CAD leader line pointing from a 3D target to clean frameless annotation."""
    ax, ay = int(anchor_x), int(anchor_y)
    ex, ey = ax + elbow_dx, ay + elbow_dy
    sx = ex + (shelf_len if elbow_dx >= 0 else -shelf_len)

    # Target precision dot + open ring
    draw.ellipse([ax - 6, ay - 6, ax + 6, ay + 6], fill=accent_col)
    draw.ellipse([ax - 14, ay - 14, ax + 14, ay + 14], outline=line_col, width=2)

    # 45-degree leader polyline + horizontal underline shelf
    draw.line([(ax, ay), (ex, ey), (sx, ey)], fill=line_col, width=2)

    # Frameless text sitting cleanly on the drafting shelf
    tx = min(ex, sx) + 6
    draw.text((tx, ey - 36), text_top, font=fonts["sans_sm"], fill=text_col)
    if text_sub:
        draw.text((tx, ey + 6), text_sub, font=fonts["mono_xs"], fill=accent_col)


def draw_film_edge_code(
    overlay: Image.Image,
    *,
    x: int,
    y_center: int,
    code_text: str,
    font: Any,
    color: tuple[int, int, int, int],
) -> None:
    """Vertical 35mm film / engineering drawing margin stamp rotated 90 degrees CCW."""
    tmp = Image.new("RGBA", (620, 44), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    td.text((8, 8), code_text, font=font, fill=color)
    rot = tmp.rotate(90, expand=True)
    overlay.alpha_composite(rot, dest=(x, y_center - rot.height // 2))
