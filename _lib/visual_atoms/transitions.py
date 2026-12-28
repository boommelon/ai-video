"""Slot 5: High-Impact Species-Switch Transition Atoms (PyTorch CUDA / Tensor-native).

  1. apply_invert_beat_flash : 2-frame photographic negative inversion punch on exact beat drop
  2. apply_blueprint_curtain : Architectural ruler wipe slicing cleanly from one visual species into another
"""
from __future__ import annotations

import torch


def apply_invert_beat_flash(
    canvas: torch.Tensor,
    t: float,
    flash_centers: list[float],
    half_width_s: float = 0.028,
) -> torch.Tensor:
    """Invert frame luminance & chroma cleanly for ~2 frames on exact beat impact."""
    for fc in flash_centers:
        if abs(t - fc) <= half_width_s:
            return torch.clamp(1.0 - canvas, 0.0, 1.0)
    return canvas


def apply_blueprint_curtain(
    canvas_a: torch.Tensor,
    canvas_b: torch.Tensor,
    grid_y: torch.Tensor,
    progress: float,
    ruler_rgb: tuple[float, float, float] = (0.98, 0.99, 1.0),
) -> torch.Tensor:
    """Razor-sharp upward architectural drafting curtain wiping canvas_a into canvas_b."""
    if progress <= 0.0:
        return canvas_a
    if progress >= 1.0:
        return canvas_b
    # grid_y goes from +1 (top) to -1 (bottom); wipe rises from -1.05 up to +1.05
    cut_y = -1.05 + 2.10 * progress
    mask_b = (grid_y <= cut_y).float().unsqueeze(0)
    out = canvas_a * (1.0 - mask_b) + canvas_b * mask_b

    # Crisp architectural white ruler seam + subtle shadow edge
    seam = torch.exp(-(((grid_y - cut_y) / 0.008) ** 2))
    out[0] = torch.clamp(out[0] * (1.0 - seam) + ruler_rgb[0] * seam, 0.0, 1.0)
    out[1] = torch.clamp(out[1] * (1.0 - seam) + ruler_rgb[1] * seam, 0.0, 1.0)
    out[2] = torch.clamp(out[2] * (1.0 - seam) + ruler_rgb[2] * seam, 0.0, 1.0)
    return out
