"""Slot 1: Surface / Backdrop Material Atoms (PyTorch CUDA / Tensor-native).

Replaces generic pure-black neon backdrops with physical architectural & print materials:
  1. render_surface_daylight_concrete : Warm studio concrete tabletop with 45-deg sunlight gradient & stone micro-grain
  2. render_surface_klein_blueprint   : International Klein Blue CAD architectural blueprint with crisp white grid & ruler ticks
  3. render_surface_swiss_porcelain   : Off-white archival Swiss cotton paper with fine baseline grid & soft studio vignette
"""
from __future__ import annotations

import torch


def render_surface_daylight_concrete(
    wx: torch.Tensor,
    wy: torch.Tensor,
    grid_x: torch.Tensor,
    grid_y: torch.Tensor,
    valid: torch.Tensor,
    arena_x: float,
    arena_y: float,
) -> torch.Tensor:
    """Warm architectural daylight concrete studio surface (#ECE9E2 -> #DFDBD2)."""
    # Soft studio directional sunlight from top-left (+y, -x)
    sun = torch.clamp(0.55 + 0.28 * grid_y - 0.18 * grid_x, 0.25, 1.05)

    # Tactile concrete micro-texture (deterministic high-freq procedural stone)
    tex1 = torch.sin(wx * 48.0 + torch.cos(wy * 37.0)) * 0.008
    tex2 = torch.cos(wx * 131.0 - wy * 97.0) * 0.005
    grain = tex1 + tex2

    # Warm archival studio off-white/stone base
    bg_r = 0.895 * (0.90 + 0.12 * sun) + grain
    bg_g = 0.882 * (0.90 + 0.12 * sun) + grain
    bg_b = 0.856 * (0.90 + 0.12 * sun) + grain
    canvas = torch.stack([bg_r, bg_g, bg_b], dim=0)

    # Recessed architectural board surface inside arena (slightly deeper matte concrete)
    in_arena = (wx.abs() <= arena_x) & (wy.abs() <= arena_y) & valid
    board_r = 0.845 * (0.92 + 0.10 * sun) + grain * 1.4
    board_g = 0.832 * (0.92 + 0.10 * sun) + grain * 1.4
    board_b = 0.806 * (0.92 + 0.10 * sun) + grain * 1.4

    # Subtle architectural drafting cross-ticks every 0.35 units (NOT glowing neon!)
    tx = (torch.remainder(wx + 0.175, 0.35) - 0.175).abs()
    ty = (torch.remainder(wy + 0.175, 0.35) - 0.175).abs()
    hair_x = torch.exp(-((tx / 0.0045) ** 2))
    hair_y = torch.exp(-((ty / 0.0045) ** 2))
    # Subtle grid lines + slightly darker intersection crosses
    sub_grid = torch.clamp(hair_x + hair_y, 0.0, 1.0) * 0.055
    cross_dot = (hair_x * hair_y) * 0.16

    # Matte ink-black 2px crisp arena border (Braun / Swiss precision)
    dist_edge = torch.maximum(wx.abs() - arena_x, wy.abs() - arena_y)
    border = torch.exp(-((dist_edge / 0.011) ** 2)) * valid.float()
    # Recessed inner shadow along top/left wall of arena
    inner_sh = (
        in_arena.float()
        * (
            torch.exp(-((arena_y - wy).clamp(min=0.0) / 0.085)) * 0.12
            + torch.exp(-((wx + arena_x).clamp(min=0.0) / 0.085)) * 0.08
        )
    )

    in_f = in_arena.float()
    canvas[0] = canvas[0] * (1.0 - in_f) + (board_r - sub_grid - cross_dot - inner_sh) * in_f
    canvas[1] = canvas[1] * (1.0 - in_f) + (board_g - sub_grid - cross_dot - inner_sh) * in_f
    canvas[2] = canvas[2] * (1.0 - in_f) + (board_b - sub_grid - cross_dot - inner_sh) * in_f

    # Crisp dark charcoal architectural frame line
    canvas[0] = canvas[0] * (1.0 - border * 0.78) + 0.10 * border * 0.78
    canvas[1] = canvas[1] * (1.0 - border * 0.78) + 0.11 * border * 0.78
    canvas[2] = canvas[2] * (1.0 - border * 0.78) + 0.13 * border * 0.78

    return torch.clamp(canvas, 0.0, 1.0)


def render_surface_klein_blueprint(
    wx: torch.Tensor,
    wy: torch.Tensor,
    grid_x: torch.Tensor,
    grid_y: torch.Tensor,
    valid: torch.Tensor,
    arena_x: float,
    arena_y: float,
    warm_gold_mix: float = 0.0,
) -> torch.Tensor:
    """International Klein Blue CAD engineering blueprint (#0A359C) with sharp white drafting grid."""
    # Rich cyanotype paper luminance gradient (brighter center, deep cobalt corners)
    rad = torch.sqrt(grid_x * grid_x + grid_y * grid_y + 1e-6)
    paper_v = torch.clamp(1.06 - 0.24 * rad, 0.72, 1.06)
    paper_tex = torch.sin(wx * 62.0 + wy * 51.0) * 0.008 + torch.cos(wx * 140.0 - wy * 110.0) * 0.005

    # Pure Klein Blue base (shifts subtly richer navy-cobalt during golden climax for contrast)
    base_r = (0.042 * (1.0 - 0.35 * warm_gold_mix)) * paper_v + paper_tex
    base_g = (0.205 * (1.0 - 0.28 * warm_gold_mix)) * paper_v + paper_tex
    base_b = (0.615 * (1.0 - 0.22 * warm_gold_mix)) * paper_v + paper_tex
    canvas = torch.stack([base_r, base_g, base_b], dim=0)

    # Major + minor architectural CAD grid (every 0.35 major, 0.0875 minor)
    maj_x = torch.exp(-(((torch.remainder(wx + 0.175, 0.35) - 0.175) / 0.0065) ** 2))
    maj_y = torch.exp(-(((torch.remainder(wy + 0.175, 0.35) - 0.175) / 0.0065) ** 2))
    min_x = torch.exp(-(((torch.remainder(wx + 0.04375, 0.0875) - 0.04375) / 0.004) ** 2))
    min_y = torch.exp(-(((torch.remainder(wy + 0.04375, 0.0875) - 0.04375) / 0.004) ** 2))

    in_arena = (wx.abs() <= arena_x) & (wy.abs() <= arena_y) & valid
    dist_edge = torch.maximum(wx.abs() - arena_x, wy.abs() - arena_y)
    fade = valid.float() * torch.exp(-0.07 * torch.clamp(dist_edge, 0.0, 12.0))

    grid_white = (
        torch.clamp(maj_x + maj_y, 0.0, 1.0) * 0.24
        + torch.clamp(min_x + min_y, 0.0, 1.0) * 0.075 * in_arena.float()
    ) * fade

    # Double-ruled architectural drawing border around arena
    outer_rule = torch.exp(-(((dist_edge - 0.055) / 0.007) ** 2)) * valid.float()
    inner_rule = torch.exp(-((dist_edge / 0.011) ** 2)) * valid.float()
    # Corner drafting crosshairs outside arena corners
    cx = (wx.abs() - (arena_x + 0.055)).abs()
    cy = (wy.abs() - (arena_y + 0.055)).abs()
    corner_ticks = (
        (torch.exp(-((cx / 0.006) ** 2)) * (cy < 0.16).float())
        + (torch.exp(-((cy / 0.006) ** 2)) * (cx < 0.16).float())
    ) * valid.float()

    ink_w = torch.clamp(grid_white + outer_rule * 0.52 + inner_rule * 0.92 + corner_ticks * 0.85, 0.0, 1.0)
    canvas[0] = torch.clamp(canvas[0] + ink_w * 0.90, 0.0, 1.0)
    canvas[1] = torch.clamp(canvas[1] + ink_w * 0.94, 0.0, 1.0)
    canvas[2] = torch.clamp(canvas[2] + ink_w * 0.98, 0.0, 1.0)
    return canvas


def render_surface_swiss_porcelain(
    grid_x: torch.Tensor,
    grid_y: torch.Tensor,
) -> torch.Tensor:
    """Gallery-grade archival cotton paper / white porcelain surface (#F4F1EA) for crisp editorial epilogue."""
    rad = torch.sqrt(grid_x * grid_x + grid_y * grid_y + 1e-6)
    vig = torch.clamp(1.02 - 0.07 * rad, 0.90, 1.02)
    fiber = torch.sin(grid_x * 380.0 + grid_y * 90.0) * 0.004 + torch.cos(grid_y * 410.0) * 0.003

    r = 0.956 * vig + fiber
    g = 0.945 * vig + fiber
    b = 0.918 * vig + fiber
    canvas = torch.stack([r, g, b], dim=0)

    # Ultra-subtle Swiss editorial 6-column vertical hairlines
    col_x = torch.exp(-(((torch.remainder(grid_x + 0.09, 0.18) - 0.09) / 0.0022) ** 2)) * 0.032
    canvas -= col_x.unsqueeze(0)
    return torch.clamp(canvas, 0.0, 1.0)
