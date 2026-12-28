#!/usr/bin/env python3
"""b004 (V2 Visual-Atoms Edition): Daylight Brutalist x Klein Blue Blueprint x Swiss Editorial.

Zero black neon backdrop. Zero top-left rounded pills. Zero centered frosted-glass boxes.
Assembled directly from `_lib/visual_atoms/`:
  - Act 1 (0.00 - 5.625s):  Daylight warm concrete tabletop + physical drop-shadow charcoal/orange blocks
                            + oversized monumental behind-subject '8.3' + Swiss hairline header
  - Act 2 (5.625 - 6.5625s): 2-frame negative invert beat flash + upward architectural blueprint curtain
                             revealing International Klein Blue CAD world + frameless bold white '往上看一眼'
  - Act 3 (6.5625 - 15.9375s): Klein Blue CAD blueprint + crisp white 3-bounce laser trajectory
                               + 45-deg architectural leader callout + vertical 35mm margin code
                               + roof-tunnel CU & wide stadium golden/orange shard cascade -> 672.6
  - Act 4 (15.9375 - 19.50s): 2-frame invert flash + curtain wipe into Swiss off-white cotton paper
                              + frameless editorial split quote with solid safety-orange highlight bar
                              + tilted physical rubber stamp slam ('破局 / DIM-02')
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw, ImageFont

# Allow importing visual_atoms whether running from cloud repo or Windows staging dir
THIS_DIR = Path(__file__).resolve().parent
for cand in [THIS_DIR, *THIS_DIR.parents, *[p / "_lib" for p in THIS_DIR.parents]]:
    if (cand / "visual_atoms").is_dir():
        sys.path.insert(0, str(cand))
        break

from visual_atoms import (
    apply_blueprint_curtain,
    apply_invert_beat_flash,
    draw_arch_leader_callout,
    draw_behind_subject_giant,
    draw_editorial_split_quote,
    draw_film_edge_code,
    draw_rubber_stamp_seal,
    draw_swiss_hairline_header,
    render_surface_daylight_concrete,
    render_surface_klein_blueprint,
    render_surface_swiss_porcelain,
)

# Reuse exact same deterministic physics choreography so audio crystal notes remain 0ms locked!
from render_b004_cuda import (
    ARENA_X,
    ARENA_Y,
    BPM,
    DURATION_S,
    PADDLE_Y,
    camera_for_time,
    clamp,
    lerp,
    make_camera_basis,
    project_3d,
    simulate_world,
    smoothstep,
)


def load_atom_fonts() -> dict[str, Any]:
    font_dir = r"C:\Windows\Fonts" if os.name == "nt" else "/usr/share/fonts/opentype/noto"

    def try_font(names: list[str], size: int, weight: int | None = None):
        for n in names:
            p = os.path.join(font_dir, n) if not os.path.isabs(n) else n
            if os.path.exists(p):
                try:
                    ft = ImageFont.truetype(p, size)
                    if weight is not None and hasattr(ft, "set_variation_by_axes"):
                        try:
                            ft.set_variation_by_axes([weight])
                        except Exception:
                            pass
                    return ft
                except Exception:
                    pass
        return ImageFont.load_default()

    sans_bold = ["msyhbd.ttc", "NotoSansSC-VF.ttf", "simhei.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]
    serif_bold = ["NotoSerifSC-VF.ttf", "msyhbd.ttc", "simsun.ttc", "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"]
    mono_bold = ["consolab.ttf", "msyhbd.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"]

    return {
        "mono_xs": try_font(mono_bold, 20),
        "mono_sm": try_font(mono_bold, 24),
        "sans_xs": try_font(sans_bold, 22),
        "sans_sm": try_font(sans_bold, 28),
        "sans_md": try_font(sans_bold, 34),
        "score_xl": try_font(mono_bold, 76),
        "giant_bg": try_font(mono_bold, 370),
        "lift_hero": try_font(serif_bold, 92, weight=700),
        "quote_xl": try_font(serif_bold, 58, weight=700),
        "stamp_main": try_font(serif_bold, 50, weight=700),
        "stamp_sub": try_font(mono_bold, 21),
    }


class VisualAtomsRenderer:
    """Renders 3 distinct material worlds stitched seamlessly with Visual Atoms."""

    def __init__(self, W: int, H: int, device: torch.device):
        self.W = W
        self.H = H
        self.device = device
        ys = torch.linspace(1.0, -1.0, H, device=device, dtype=torch.float32)
        xs = torch.linspace(-W / H, W / H, W, device=device, dtype=torch.float32)
        self.grid_y, self.grid_x = torch.meshgrid(ys, xs, indexing="ij")
        self.fonts = load_atom_fonts()

        # Crisp subtle specular bloom kernel (only for Klein Blue white laser & gold climax, NOT murky neon fog)
        k = 13
        x = torch.arange(k, device=device, dtype=torch.float32) - k // 2
        g = torch.exp(-0.5 * (x / 2.6) ** 2)
        self.k_crisp = g / g.sum()

        # Precompute subtle warm gallery paper base for S07 epilogue
        self.porcelain_bg = render_surface_swiss_porcelain(self.grid_x, self.grid_y)

    def _blur_crisp(self, img: torch.Tensor) -> torch.Tensor:
        k = self.k_crisp.numel()
        kh = self.k_crisp.view(1, 1, 1, k).expand(3, 1, 1, k)
        kv = self.k_crisp.view(1, 1, k, 1).expand(3, 1, k, 1)
        out = F.conv2d(img, kh, padding=(0, k // 2), groups=3)
        return F.conv2d(out, kv, padding=(k // 2, 0), groups=3)

    def _render_daylight_scene(
        self,
        st: dict[str, Any],
        wx: torch.Tensor,
        wy: torch.Tensor,
        valid: torch.Tensor,
        cam_pos: np.ndarray,
        right: np.ndarray,
        up: np.ndarray,
        fwd: np.ndarray,
        fov_deg: float,
    ) -> torch.Tensor:
        """World 1 (Act 1): Daylight warm architectural concrete + solid matte Braun blocks + soft drop shadows."""
        canvas = render_surface_daylight_concrete(wx, wy, self.grid_x, self.grid_y, valid, ARENA_X, ARENA_Y)

        # ---- BEHIND-SUBJECT MONUMENTAL TYPOGRAPHY ('8.3') PRINTED ONTO TABLETOP BEFORE 3D BLOCKS! ----
        bg_np = (canvas.permute(1, 2, 0).clamp(0.0, 1.0) * 255.0).to(torch.uint8).cpu().numpy()
        bg_pil = Image.fromarray(bg_np, mode="RGB")
        giant_txt = f"{st['score']:.1f}" if st["score"] >= 1.0 else "0.0"
        bg_pil = draw_behind_subject_giant(
            bg_pil,
            text=giant_txt,
            cx=520,
            cy=1010,
            font=self.fonts["giant_bg"],
            color=(172, 166, 156, 118),
        )
        canvas = torch.from_numpy(np.asarray(bg_pil, dtype=np.float32) / 255.0).to(self.device).permute(2, 0, 1)

        # Sunlight comes from top-left (-x, +y), so physical drop shadows cast toward bottom-right (+0.055, -0.065)
        sh_dx, sh_dy = 0.058, -0.068

        # ---- 1. PHYSICAL DROP SHADOWS FOR BRICKS, PADDLE & BALL ----
        shadow_acc = torch.zeros_like(wx)
        if st["bricks"]:
            for bx, by, hw, hh, tier, bflash, bcrack in st["bricks"]:
                sdx = (wx - (bx + sh_dx)).abs() - hw
                sdy = (wy - (by + sh_dy)).abs() - hh
                dist = torch.clamp(torch.maximum(sdx, sdy), min=0.0)
                sh_m = torch.exp(-((dist / 0.032) ** 2)) * valid.float()
                shadow_acc = torch.maximum(shadow_acc, sh_m * 0.24)

        # Paddle shadow
        px, phw, phh = st["paddle_x"], st["paddle_hw"], 0.044
        psdx = (wx - (px + sh_dx * 0.85)).abs() - phw
        psdy = (wy - (PADDLE_Y + sh_dy * 0.85)).abs() - phh
        p_sh = torch.exp(-((torch.clamp(torch.maximum(psdx, psdy), min=0.0) / 0.026) ** 2)) * valid.float()
        shadow_acc = torch.maximum(shadow_acc, p_sh * 0.26)

        # Ball shadow
        for bl in st["balls"]:
            bd2 = (wx - (bl["x"] + sh_dx * 0.9)) ** 2 + (wy - (bl["y"] + sh_dy * 0.9)) ** 2
            shadow_acc = torch.maximum(shadow_acc, torch.exp(-bd2 / (0.068 ** 2)) * 0.28 * valid.float())

        canvas = canvas * (1.0 - shadow_acc.unsqueeze(0))

        # ---- 2. SOLID INDUSTRIAL BLOCKS (DIETER RAMS / BRAUN MATTE CHARCOAL & SAFETY ORANGE) ----
        if st["bricks"]:
            for bx, by, hw, hh, tier, bflash, bcrack in st["bricks"]:
                dx_b = (wx - bx).abs()
                dy_b = (wy - by).abs()
                inside = (dx_b <= hw) & (dy_b <= hh) & valid
                if not inside.any():
                    continue
                # Extruded crisp side bevel feel (top-left lighter, bottom-right darker)
                grad = torch.clamp(0.5 + 0.45 * ((wy - by) / hh - (wx - bx) / hw), 0.0, 1.0)
                edge_d = torch.minimum(hw - dx_b, hh - dy_b)
                bevel_hi = torch.exp(-((edge_d / 0.011) ** 2)) * ((wy - by > 0) | (wx - bx < 0)).float() * 0.14
                bevel_lo = torch.exp(-((edge_d / 0.011) ** 2)) * ((wy - by <= 0) & (wx - bx >= 0)).float() * 0.14

                if tier == 0:
                    # Industrial Safety Orange stubborn wall (#EC4D24)
                    cr, cg, cb = 0.90, 0.29, 0.14
                elif tier == 1:
                    # Deep Matte Charcoal (#25272C)
                    cr, cg, cb = 0.16, 0.17, 0.19
                else:
                    # Raw Brushed Warm Concrete-Slate (#4C5159)
                    cr, cg, cb = 0.30, 0.32, 0.35

                # Crisp hit flash shifts briefly toward warm white
                fl = float(bflash) * 0.45
                lit = 0.88 + 0.22 * grad + bevel_hi - bevel_lo
                # Diagonal hairline crack in bright cream if damaged
                crk = 0.0
                if bcrack > 0.1:
                    crk = torch.exp(-(((wx - bx) * 0.7 - (wy - by) * 1.15) / 0.007) ** 2) * float(bcrack) * 0.75

                canvas[0] = torch.where(inside, torch.clamp(cr * lit + fl + crk, 0.0, 1.0), canvas[0])
                canvas[1] = torch.where(inside, torch.clamp(cg * lit + fl + crk * 0.95, 0.0, 1.0), canvas[1])
                canvas[2] = torch.where(inside, torch.clamp(cb * lit + fl + crk * 0.85, 0.0, 1.0), canvas[2])

        # ---- 3. SOLID MATTE CHARCOAL MECHANICAL PADDLE WITH SAFETY-ORANGE CORE STRIPE ----
        p_in = ((wx - px).abs() <= phw) & ((wy - PADDLE_Y).abs() <= phh) & valid
        p_stripe = p_in & ((wx - px).abs() <= phw * 0.34)
        ht = st["paddle_heat"]
        # Base dark charcoal -> stripe flares blazing safety orange when overheating
        canvas[0] = torch.where(p_in, torch.where(p_stripe, torch.full_like(wx, 0.95), torch.full_like(wx, 0.14 + 0.18 * ht)), canvas[0])
        canvas[1] = torch.where(p_in, torch.where(p_stripe, torch.full_like(wx, 0.31), torch.full_like(wx, 0.15)), canvas[1])
        canvas[2] = torch.where(p_in, torch.where(p_stripe, torch.full_like(wx, 0.13), torch.full_like(wx, 0.17)), canvas[2])

        # ---- 4. SOLID SAFETY-ORANGE PHYSICAL SPHERE + TACTILE INK IMPACT RINGS ----
        for rx, ry, rrad, ralpha, _ in st["rings"]:
            rd = torch.sqrt((wx - rx) ** 2 + (wy - ry) ** 2 + 1e-6)
            rmask = torch.exp(-((rd - rrad) / 0.011) ** 2) * float(ralpha) * 0.75 * valid.float()
            canvas[0] = canvas[0] * (1.0 - rmask) + 0.93 * rmask
            canvas[1] = canvas[1] * (1.0 - rmask) + 0.29 * rmask
            canvas[2] = canvas[2] * (1.0 - rmask) + 0.13 * rmask

        for bl in st["balls"]:
            bx, by = bl["x"], bl["y"]
            # Dotted architectural motion trail (clean ink dots, zero blurry neon!)
            tr = bl["trail"]
            nt = len(tr)
            for ti, (tx, ty) in enumerate(tr[::3]):
                frac = (ti * 3 + 1) / max(nt, 1)
                d2 = (wx - tx) ** 2 + (wy - ty) ** 2
                dot = (d2 <= (0.014 * frac + 0.006) ** 2).float() * frac * 0.55 * valid.float()
                canvas[0] = canvas[0] * (1.0 - dot) + 0.92 * dot
                canvas[1] = canvas[1] * (1.0 - dot) + 0.30 * dot
                canvas[2] = canvas[2] * (1.0 - dot) + 0.14 * dot

            # Solid shaded 3D marble sphere with top-left studio specular highlight
            r_ball = 0.056
            d2 = (wx - bx) ** 2 + (wy - by) ** 2
            in_b = (d2 <= r_ball * r_ball) & valid
            nz = torch.sqrt(torch.clamp(1.0 - d2 / (r_ball * r_ball), 0.0, 1.0))
            nx = (wx - bx) / r_ball
            ny = (wy - by) / r_ball
            diff = torch.clamp(-0.45 * nx + 0.55 * ny + 0.70 * nz, 0.25, 1.0)
            spec = torch.clamp((-0.40 * nx + 0.45 * ny + 0.80 * nz), 0.0, 1.0) ** 18 * 0.65
            canvas[0] = torch.where(in_b, torch.clamp(0.95 * diff + spec, 0.0, 1.0), canvas[0])
            canvas[1] = torch.where(in_b, torch.clamp(0.30 * diff + spec, 0.0, 1.0), canvas[1])
            canvas[2] = torch.where(in_b, torch.clamp(0.13 * diff + spec, 0.0, 1.0), canvas[2])

        # ---- 5. SOLID FLYING CHARCOAL/ORANGE SHARDS ----
        if st["shards"]:
            for sx3, sy3, sz3, ssize, salpha, _ in st["shards"]:
                pr_pt = project_3d(np.array([sx3, sy3, sz3], dtype=np.float32), cam_pos, right, up, fwd, fov_deg, self.W, self.H)
                if pr_pt is None:
                    continue
                px2, py2, pz = pr_pt
                if 0 <= px2 < self.W and 0 <= py2 < self.H:
                    r_int = max(2, int(clamp((ssize / pz) * self.H * 0.65, 2.0, 12.0)))
                    ix, iy = int(px2), int(py2)
                    x0, x1 = max(0, ix - r_int), min(self.W, ix + r_int + 1)
                    y0, y1 = max(0, iy - r_int), min(self.H, iy + r_int + 1)
                    a = float(salpha) * 0.92
                    canvas[0, y0:y1, x0:x1] = canvas[0, y0:y1, x0:x1] * (1 - a) + 0.92 * a
                    canvas[1, y0:y1, x0:x1] = canvas[1, y0:y1, x0:x1] * (1 - a) + 0.28 * a
                    canvas[2, y0:y1, x0:x1] = canvas[2, y0:y1, x0:x1] * (1 - a) + 0.13 * a

        return torch.clamp(canvas, 0.0, 1.0)

    def _render_blueprint_scene(
        self,
        st: dict[str, Any],
        wx: torch.Tensor,
        wy: torch.Tensor,
        valid: torch.Tensor,
        cam_pos: np.ndarray,
        right: np.ndarray,
        up: np.ndarray,
        fwd: np.ndarray,
        fov_deg: float,
    ) -> torch.Tensor:
        """World 2 (Act 2 & 3): International Klein Blue Architectural CAD Blueprint + razor white trajectories + safety-yellow/orange climax."""
        t = st["t"]
        phase = st["phase"]
        gold_k = smoothstep(10.30, 13.80, t)
        canvas = render_surface_klein_blueprint(wx, wy, self.grid_x, self.grid_y, valid, ARENA_X, ARENA_Y, warm_gold_mix=gold_k)

        # ---- 1. CAD WIREFRAME + FROSTED TRANSLUCENT ARCHITECTURAL BRICKS ----
        if st["bricks"]:
            for bx, by, hw, hh, tier, bflash, bcrack in st["bricks"]:
                dx_b = (wx - bx).abs()
                dy_b = (wy - by).abs()
                inside = (dx_b <= hw) & (dy_b <= hh) & valid
                if not inside.any():
                    continue
                edge_d = torch.minimum(hw - dx_b, hh - dy_b)
                wire = torch.exp(-((edge_d / 0.010) ** 2))
                # Subtle architectural diagonal hatching inside tier 0/1 bricks
                hatch = (torch.sin((wx - bx + wy - by) * 95.0) > 0.72).float() * 0.09

                if tier == 2:
                    # Top crown bricks: solid luminous Safety Gold / Architectural Amber (#FFC933)
                    fill_r, fill_g, fill_b = 0.96, 0.74, 0.16
                    edge_r, edge_g, edge_b = 1.00, 0.96, 0.80
                    fill_a = 0.82
                elif tier == 1:
                    # Mid CAD frosted glass white-blue blocks
                    fill_r, fill_g, fill_b = 0.78, 0.89, 1.00
                    edge_r, edge_g, edge_b = 1.00, 1.00, 1.00
                    fill_a = 0.22 + hatch
                else:
                    # Lower CAD outline blocks
                    fill_r, fill_g, fill_b = 0.65, 0.82, 1.00
                    edge_r, edge_g, edge_b = 0.96, 0.98, 1.00
                    fill_a = 0.14 + hatch

                fl = float(bflash) * 0.75
                br = canvas[0] * (1.0 - fill_a) + fill_r * fill_a + wire * edge_r * 0.88 + fl
                bg = canvas[1] * (1.0 - fill_a) + fill_g * fill_a + wire * edge_g * 0.88 + fl
                bb = canvas[2] * (1.0 - fill_a) + fill_b * fill_a + wire * edge_b * 0.88 + fl
                canvas[0] = torch.where(inside, torch.clamp(br, 0.0, 1.35), canvas[0])
                canvas[1] = torch.where(inside, torch.clamp(bg, 0.0, 1.35), canvas[1])
                canvas[2] = torch.where(inside, torch.clamp(bb, 0.0, 1.35), canvas[2])

        # ---- 2. PRECISION CAD CALIPER PADDLE (PURE WHITE + SAFETY YELLOW CENTER MARK) ----
        px, phw, phh = st["paddle_x"], st["paddle_hw"], 0.042
        p_in = ((wx - px).abs() <= phw) & ((wy - PADDLE_Y).abs() <= phh) & valid
        p_mid = p_in & ((wx - px).abs() <= 0.032)
        canvas[0] = torch.where(p_in, torch.where(p_mid, torch.full_like(wx, 1.00), torch.full_like(wx, 0.97)), canvas[0])
        canvas[1] = torch.where(p_in, torch.where(p_mid, torch.full_like(wx, 0.78), torch.full_like(wx, 0.98)), canvas[1])
        canvas[2] = torch.where(p_in, torch.where(p_mid, torch.full_like(wx, 0.16), torch.full_like(wx, 1.00)), canvas[2])

        # ---- 3. PREDICTED LANDING ARCHITECTURAL CROSSHAIR RETICLE ----
        if st["reticle_x"] is not None and phase in (3, 4, 5):
            rx, ry = st["reticle_x"], PADDLE_Y + 0.02
            rd = torch.sqrt((wx - rx) ** 2 + (wy - ry) ** 2 + 1e-6)
            ring_r = 0.115 + 0.012 * math.sin(t * 12.0)
            ret = torch.clamp(
                torch.exp(-((rd - ring_r) / 0.009) ** 2)
                + torch.exp(-((wx - rx) / 0.006) ** 2) * ((wy - ry).abs() < 0.17).float() * 0.85
                + torch.exp(-((wy - ry) / 0.006) ** 2) * ((wx - rx).abs() < 0.17).float() * 0.85,
                0.0,
                1.2,
            ) * valid.float()
            # Razor safety-yellow drafting reticle on Klein Blue!
            canvas[0] = torch.clamp(canvas[0] + ret * 1.05, 0.0, 1.35)
            canvas[1] = torch.clamp(canvas[1] + ret * 0.84, 0.0, 1.35)
            canvas[2] = torch.clamp(canvas[2] + ret * 0.15, 0.0, 1.35)

        # ---- 4. RAZOR WHITE/YELLOW 3-BOUNCE CAD TRAJECTORY LASER ----
        lpts = st["laser_pts"]
        if len(lpts) >= 2 and phase in (3, 4, 5):
            for i in range(len(lpts) - 1):
                x0, y0 = lpts[i]
                x1, y1 = lpts[i + 1]
                vx_s, vy_s = x1 - x0, y1 - y0
                seg_l2 = vx_s * vx_s + vy_s * vy_s + 1e-8
                seg_l = math.sqrt(seg_l2)
                proj = torch.clamp(((wx - x0) * vx_s + (wy - y0) * vy_s) / seg_l2, 0.0, 1.0)
                cx, cy = x0 + proj * vx_s, y0 + proj * vy_s
                d2 = (wx - cx) ** 2 + (wy - cy) ** 2
                # Crisp CAD dashed trajectory laser (bold enough to read instantly on mobile!)
                dash = (torch.sin(proj * seg_l * 24.0 - t * 24.0) > -0.35).float()
                lg = torch.exp(-d2 / (0.0135 ** 2)) * (0.45 + 0.55 * dash) * (0.93 ** i) * valid.float()
                canvas[0] = torch.clamp(canvas[0] + lg * 1.15, 0.0, 1.45)
                canvas[1] = torch.clamp(canvas[1] + lg * 0.96, 0.0, 1.45)
                canvas[2] = torch.clamp(canvas[2] + lg * 0.45, 0.0, 1.45)
                if i > 0:
                    nd = torch.sqrt((wx - x0) ** 2 + (wy - y0) ** 2 + 1e-6)
                    node = torch.exp(-(((nd - 0.048) / 0.012) ** 2)) * valid.float()
                    canvas[0] = torch.clamp(canvas[0] + node * 1.15, 0.0, 1.45)
                    canvas[1] = torch.clamp(canvas[1] + node * 0.95, 0.0, 1.45)
                    canvas[2] = torch.clamp(canvas[2] + node * 0.30, 0.0, 1.45)

        # ---- 5. SHOCKWAVE RINGS & PURE WHITE / GOLD ORBS ----
        for rx, ry, rrad, ralpha, _ in st["rings"]:
            rd = torch.sqrt((wx - rx) ** 2 + (wy - ry) ** 2 + 1e-6)
            rmask = torch.exp(-((rd - rrad) / 0.015) ** 2) * float(ralpha) * valid.float()
            canvas[0] = torch.clamp(canvas[0] + rmask * 1.05, 0.0, 1.4)
            canvas[1] = torch.clamp(canvas[1] + rmask * 0.92, 0.0, 1.4)
            canvas[2] = torch.clamp(canvas[2] + rmask * 0.55, 0.0, 1.4)

        for bl in st["balls"]:
            bx, by, cm = bl["x"], bl["y"], bl["cm"]
            oc = (1.00, 0.98, 0.95) if cm == 1 else (1.00, 0.84, 0.22)
            tr = bl["trail"]
            nt = len(tr)
            for ti, (tx, ty) in enumerate(tr[::2]):
                frac = (ti * 2 + 1) / max(nt, 1)
                d2 = (wx - tx) ** 2 + (wy - ty) ** 2
                tg = torch.exp(-d2 / ((0.018 * frac + 0.010) ** 2)) * (frac ** 2) * 0.55 * valid.float()
                canvas[0] = torch.clamp(canvas[0] + tg * oc[0], 0.0, 1.4)
                canvas[1] = torch.clamp(canvas[1] + tg * oc[1], 0.0, 1.4)
                canvas[2] = torch.clamp(canvas[2] + tg * oc[2], 0.0, 1.4)

            d2 = (wx - bx) ** 2 + (wy - by) ** 2
            core = (d2 <= 0.052 ** 2).float() * valid.float()
            halo = torch.exp(-d2 / (0.11 ** 2)) * 0.45 * valid.float()
            canvas[0] = torch.clamp(canvas[0] * (1.0 - core) + core * 1.15 + halo * oc[0], 0.0, 1.5)
            canvas[1] = torch.clamp(canvas[1] * (1.0 - core) + core * 1.12 + halo * oc[1], 0.0, 1.5)
            canvas[2] = torch.clamp(canvas[2] * (1.0 - core) + core * 1.08 + halo * oc[2], 0.0, 1.5)

        # ---- 6. 3D EXPLODING PAPER-CUT / GOLDEN-ORANGE SHARDS BREAKING OUT OF THE BLUEPRINT ----
        if st["shards"]:
            for idx_s, (sx3, sy3, sz3, ssize, salpha, _) in enumerate(st["shards"]):
                pr_pt = project_3d(np.array([sx3, sy3, sz3], dtype=np.float32), cam_pos, right, up, fwd, fov_deg, self.W, self.H)
                if pr_pt is None:
                    continue
                px2, py2, pz = pr_pt
                if 0 <= px2 < self.W and 0 <= py2 < self.H:
                    r_int = max(2, int(clamp((ssize / pz) * self.H * 0.72, 2.0, 14.0)))
                    ix, iy = int(px2), int(py2)
                    x0, x1 = max(0, ix - r_int), min(self.W, ix + r_int + 1)
                    y0, y1 = max(0, iy - r_int), min(self.H, iy + r_int + 1)
                    a = float(salpha)
                    # Alternate pure white paper, safety gold, and safety orange tactile chips!
                    if idx_s % 3 == 0:
                        sc = (1.00, 0.99, 0.96)
                    elif idx_s % 3 == 1:
                        sc = (1.00, 0.80, 0.18)
                    else:
                        sc = (0.96, 0.34, 0.15)
                    canvas[0, y0:y1, x0:x1] = canvas[0, y0:y1, x0:x1] * (1 - a) + sc[0] * a
                    canvas[1, y0:y1, x0:x1] = canvas[1, y0:y1, x0:x1] * (1 - a) + sc[1] * a
                    canvas[2, y0:y1, x0:x1] = canvas[2, y0:y1, x0:x1] * (1 - a) + sc[2] * a

        # Subtle crisp highlight bloom (keeps architectural CAD razor-sharp, never muddy)
        img4 = canvas.unsqueeze(0)
        hi = torch.clamp(img4 - 0.92, min=0.0)
        out = (img4 + self._blur_crisp(hi) * 0.55).squeeze(0)
        return torch.clamp(out, 0.0, 1.0)

    def _render_epilogue_porcelain(
        self,
        st: dict[str, Any],
        cam_pos: np.ndarray,
        right: np.ndarray,
        up: np.ndarray,
        fwd: np.ndarray,
        fov_deg: float,
    ) -> torch.Tensor:
        """World 3 (Act 4): Archival Swiss cotton paper + drifting geometric fragments with soft paper shadows."""
        canvas = self.porcelain_bg.clone()
        # Subtle giant monumental background '672.6' watermark in ultra-light stone grey
        bg_np = (canvas.permute(1, 2, 0).clamp(0.0, 1.0) * 255.0).to(torch.uint8).cpu().numpy()
        bg_pil = Image.fromarray(bg_np, mode="RGB")
        bg_pil = draw_behind_subject_giant(
            bg_pil,
            text="672",
            cx=510,
            cy=1240,
            font=self.fonts["giant_bg"],
            color=(214, 210, 200, 125),
        )
        canvas = torch.from_numpy(np.asarray(bg_pil, dtype=np.float32) / 255.0).to(self.device).permute(2, 0, 1)

        # Project drifting Bauhaus geometric chips (charcoal, Klein blue, safety orange) with crisp offset paper shadows
        if st["shards"]:
            for idx_s, (sx3, sy3, sz3, ssize, salpha, _) in enumerate(st["shards"][:160]):
                pr_pt = project_3d(np.array([sx3, sy3, sz3], dtype=np.float32), cam_pos, right, up, fwd, fov_deg, self.W, self.H)
                if pr_pt is None:
                    continue
                px2, py2, pz = pr_pt
                if 20 <= px2 < self.W - 20 and 20 <= py2 < self.H - 20:
                    # Keep text safe area (y in 560..1120) super airy & light
                    in_text_zone = (550 <= py2 <= 1130) and (70 <= px2 <= 890)
                    a = float(salpha) * (0.22 if in_text_zone else 0.85)
                    r_int = max(2, int(clamp((ssize / pz) * self.H * 0.65, 2.0, 11.0)))
                    ix, iy = int(px2), int(py2)
                    # Soft paper drop shadow (+6, +8)
                    sx0, sx1 = max(0, ix + 6 - r_int), min(self.W, ix + 6 + r_int + 1)
                    sy0, sy1 = max(0, iy + 8 - r_int), min(self.H, iy + 8 + r_int + 1)
                    canvas[:, sy0:sy1, sx0:sx1] *= (1.0 - a * 0.14)
                    # Colored geometric paper chip
                    x0, x1 = max(0, ix - r_int), min(self.W, ix + r_int + 1)
                    y0, y1 = max(0, iy - r_int), min(self.H, iy + r_int + 1)
                    if idx_s % 3 == 0:
                        sc = (0.06, 0.24, 0.68)  # Klein Blue
                    elif idx_s % 3 == 1:
                        sc = (0.93, 0.30, 0.14)  # Safety Orange
                    else:
                        sc = (0.14, 0.15, 0.17)  # Matte Ink Charcoal
                    canvas[0, y0:y1, x0:x1] = canvas[0, y0:y1, x0:x1] * (1 - a) + sc[0] * a
                    canvas[1, y0:y1, x0:x1] = canvas[1, y0:y1, x0:x1] * (1 - a) + sc[1] * a
                    canvas[2, y0:y1, x0:x1] = canvas[2, y0:y1, x0:x1] * (1 - a) + sc[2] * a
        return torch.clamp(canvas, 0.0, 1.0)

    def render_frame(self, st: dict[str, Any]) -> np.ndarray:
        W, H = self.W, self.H
        t = st["t"]
        phase = st["phase"]
        cam_pos, look_at, fov_deg = camera_for_time(t, st)
        right, up, fwd = make_camera_basis(cam_pos, look_at)

        # Ray-plane intersection z = 0
        tan_half = math.tan(math.radians(fov_deg * 0.5))
        r_t = torch.tensor(right, device=self.device)
        u_t = torch.tensor(up, device=self.device)
        f_t = torch.tensor(fwd, device=self.device)
        c_t = torch.tensor(cam_pos, device=self.device)

        dx = f_t[0] + self.grid_x * tan_half * r_t[0] + self.grid_y * tan_half * u_t[0]
        dy = f_t[1] + self.grid_x * tan_half * r_t[1] + self.grid_y * tan_half * u_t[1]
        dz = f_t[2] + self.grid_x * tan_half * r_t[2] + self.grid_y * tan_half * u_t[2]

        valid = dz < -1e-3
        s = torch.where(valid, -c_t[2] / torch.where(valid, dz, torch.full_like(dz, -1.0)), torch.full_like(dz, 999.0))
        valid = valid & (s > 0.0) & (s < 35.0)
        wx = c_t[0] + s * dx
        wy = c_t[1] + s * dy

        # ---- SPECIES ROUTING + ARCHITECTURAL CURTAIN TRANSITIONS ----
        if t < 5.75:
            canvas = self._render_daylight_scene(st, wx, wy, valid, cam_pos, right, up, fwd, fov_deg)
        elif t < 6.42:
            # Architectural drafting ruler curtain wiping Daylight Concrete -> Klein Blue Blueprint!
            c_day = self._render_daylight_scene(st, wx, wy, valid, cam_pos, right, up, fwd, fov_deg)
            c_bp = self._render_blueprint_scene(st, wx, wy, valid, cam_pos, right, up, fwd, fov_deg)
            wp = smoothstep(5.75, 6.42, t)
            canvas = apply_blueprint_curtain(c_day, c_bp, self.grid_y, wp, ruler_rgb=(1.0, 1.0, 1.0))
        elif t < 15.92:
            canvas = self._render_blueprint_scene(st, wx, wy, valid, cam_pos, right, up, fwd, fov_deg)
        elif t < 16.38:
            # Crisp upward wipe from Klein Blue climax -> Swiss Cotton Paper gallery epilogue!
            c_bp = self._render_blueprint_scene(st, wx, wy, valid, cam_pos, right, up, fwd, fov_deg)
            c_ep = self._render_epilogue_porcelain(st, cam_pos, right, up, fwd, fov_deg)
            wp = smoothstep(15.92, 16.38, t)
            canvas = apply_blueprint_curtain(c_bp, c_ep, self.grid_y, wp, ruler_rgb=(0.94, 0.30, 0.14))
        else:
            canvas = self._render_epilogue_porcelain(st, cam_pos, right, up, fwd, fov_deg)

        # ---- 2-FRAME NEGATIVE INVERT BEAT FLASH ON KEY DROP IMPACTS (5.63s & 15.93s) ----
        canvas = apply_invert_beat_flash(canvas, t, flash_centers=[5.635, 15.935], half_width_s=0.026)

        # Subtle analog paper/print micro-grain (extremely crisp, never muddy)
        grain = torch.randn((1, H, W), device=self.device) * 0.008
        rgb = ((canvas + grain).clamp(0.0, 1.0).permute(1, 2, 0) * 255.0).to(torch.uint8).cpu().numpy()

        # ---- VISUAL ATOMS OVERLAY LAYER (ZERO ROUNDED PILLS! ZERO FROSTED GLASS BOXES!) ----
        pil_img = Image.fromarray(rgb, mode="RGB").convert("RGBA")
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # 1. SWISS HAIRLINE FRAMELESS HEADER (safe zone x in [68, 886], y in [132, 248])
        #    Cleanly hides during the S03 curtain wipe (5.68..6.48s) so the curtain transition stays pure,
        #    and fades cleanly out as we enter S07 editorial epilogue!
        in_curtain = (5.66 <= t <= 6.48)
        curtain_fade = 0.0 if in_curtain else (smoothstep(6.48, 6.62, t) if t > 6.48 else 1.0 - smoothstep(5.55, 5.66, t))
        hud_a = int(255 * curtain_fade * (1.0 - smoothstep(15.90, 16.22, t)))
        if hud_a > 6:
            is_blue = t >= 6.45
            if not is_blue:
                # Daylight concrete palette: solid warm stone top band (0..256px) + soft fade (256..320px)
                # Guarantees 100% razor-sharp legibility even when bricks rise in S02 ECU!
                draw.rectangle([0, 0, W, 256], fill=(236, 233, 226, int(hud_a * 0.96)))
                for gy in range(256, 328, 4):
                    ga = int(hud_a * 0.96 * (1.0 - (gy - 256) / 72.0))
                    if ga > 0:
                        draw.rectangle([0, gy, W, gy + 4], fill=(236, 233, 226, ga))
                ink_p = (22, 24, 28, hud_a)
                ink_m = (98, 96, 92, hud_a)
                ink_a = (236, 77, 36, hud_a)
                idx_code = "01 // LOW-DIM GRIND"
                t_lbl = "低维盲撞"
                sub_lbl = "卡死：8.3 分" if t > 4.85 else f"盲目试错 ×{st['grind_count']}"
                strike_old = None
            else:
                # Klein Blue blueprint palette: crisp Klein Blue top band + soft fade
                draw.rectangle([0, 0, W, 256], fill=(10, 46, 140, int(hud_a * 0.92)))
                for gy in range(256, 324, 4):
                    ga = int(hud_a * 0.92 * (1.0 - (gy - 256) / 68.0))
                    if ga > 0:
                        draw.rectangle([0, gy, W, gy + 4], fill=(10, 46, 140, ga))
                ink_p = (248, 251, 255, hud_a)
                ink_m = (182, 212, 255, hud_a)
                ink_a = (255, 208, 52, hud_a) if phase >= 4 else (255, 255, 255, hud_a)
                idx_code = "02 // ELEVATED VIEW" if phase == 3 else "03 // RULE BREAKOUT"
                t_lbl = "升维预判" if phase == 3 else "规则接管"
                mul = st["score"] / 8.3
                sub_lbl = f"效率跃升 ×{mul:4.1f}" if phase >= 4 else "全息 3 折弹道已建立"
                strike_old = "8.3" if phase >= 4 else None

            draw_swiss_hairline_header(
                draw,
                x0=68,
                x1=886,
                y_top=132,
                index_code=idx_code,
                title_label=t_lbl,
                sub_label=sub_lbl,
                metric_value=f"{st['score']:.1f}",
                metric_unit="SCORE PTS",
                strike_old_value=strike_old,
                fonts=self.fonts,
                ink_primary=ink_p,
                ink_muted=ink_m,
                ink_accent=ink_a,
            )

        # 2. VERTICAL 35MM / CAD MARGIN REGISTRATION CODE ALONG LEFT BLEED
        if 6.35 <= t <= 15.90:
            code_txt = "CAD-SHEET 02 // ELEVATED PERSPECTIVE // 128 BPM"
            draw_film_edge_code(
                overlay,
                x=14,
                y_center=960,
                code_text=code_txt,
                font=self.fonts["mono_xs"],
                color=(220, 236, 255, 135),
            )
        elif t < 5.75:
            draw_film_edge_code(
                overlay,
                x=14,
                y_center=960,
                code_text="EXP-01 // BLIND TRIAL LOOP // NO FORESIGHT",
                font=self.fonts["mono_xs"],
                color=(95, 92, 86, 135),
            )

        # 3. S03 FRAMELESS HERO TYPE ('往上看一眼') WITH ARCHITECTURAL CROSSHAIR LINES (ZERO BOX!)
        if 5.72 <= t <= 6.56:
            a_in = smoothstep(5.72, 5.95, t)
            a_out = 1.0 - smoothstep(6.34, 6.56, t)
            al = int(255 * a_in * a_out)
            if al > 4:
                txt = "往上看一眼"
                bb = draw.textbbox((0, 0), txt, font=self.fonts["lift_hero"])
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                cx = 490
                ty = 780
                # Thin horizontal blueprint ruler ticks flanking the frameless display type
                draw.line([(68, ty + th // 2 + 8), (cx - tw // 2 - 28, ty + th // 2 + 8)], fill=(255, 255, 255, int(al * 0.72)), width=2)
                draw.line([(cx + tw // 2 + 28, ty + th // 2 + 8), (886, ty + th // 2 + 8)], fill=(255, 255, 255, int(al * 0.72)), width=2)
                draw.text((cx - tw // 2, ty), txt, font=self.fonts["lift_hero"], fill=(255, 255, 255, al))

        # 4. S04 ARCHITECTURAL 45-DEG LEADER CALLOUT LOCKED DEAD-ON TO 3D RETICLE CENTER!
        if phase == 3 and st["reticle_x"] is not None and 6.85 <= t <= 9.95:
            pr_r = project_3d(np.array([st["reticle_x"], PADDLE_Y + 0.02, 0.0], dtype=np.float32), cam_pos, right, up, fwd, fov_deg, W, H)
            if pr_r is not None:
                rx2, ry2, _ = pr_r
                rx2 = clamp(rx2, 120, 960)
                ry2 = clamp(ry2, 920, 1680)
                al = int(245 * smoothstep(6.85, 7.18, t) * (1.0 - smoothstep(9.62, 9.95, t)))
                if al > 6:
                    # Point leader cleanly up-left into safe center so text stays far from right/bottom edges
                    go_left = rx2 > 460
                    draw_arch_leader_callout(
                        draw,
                        anchor_x=rx2,
                        anchor_y=ry2,
                        elbow_dx=-145 if go_left else 120,
                        elbow_dy=-215,
                        shelf_len=250,
                        text_top="预测落点已锁定",
                        text_sub=f"TARGET X={st['reticle_x']:+.2f}",
                        fonts=self.fonts,
                        line_col=(255, 255, 255, int(al * 0.92)),
                        text_col=(255, 255, 255, al),
                        accent_col=(255, 208, 52, al),
                    )

        # 5. S05 ROOF TUNNEL FRAMELESS ARCHITECTURAL LEADER CALLOUT (CU HIGHLIGHT)
        if phase == 4 and 10.45 <= t <= 12.45:
            al = int(245 * smoothstep(10.45, 10.72, t) * (1.0 - smoothstep(12.15, 12.45, t)))
            if al > 6:
                draw_arch_leader_callout(
                    draw,
                    anchor_x=540,
                    anchor_y=520,
                    elbow_dx=-110,
                    elbow_dy=115,
                    shelf_len=280,
                    text_top="穿顶通道 · 连击清屏",
                    text_sub="ROOF CORRIDOR ACTIVE",
                    fonts=self.fonts,
                    line_col=(255, 255, 255, int(al * 0.90)),
                    text_col=(255, 255, 255, al),
                    accent_col=(255, 208, 52, al),
                )

        # 6. S07 SWISS EDITORIAL FRAMELESS QUOTE + TILTED SAFETY-ORANGE RUBBER STAMP (ZERO GLASS BOX!)
        if t >= 16.32:
            p1 = smoothstep(16.32, 16.85, t)
            p2 = smoothstep(16.80, 17.42, t)
            p3 = smoothstep(17.35, 17.95, t)
            p_stamp = smoothstep(17.75, 18.22, t)

            draw_editorial_split_quote(
                draw,
                x_left=92,
                y_top=618,
                kicker="03 // DIMENSION SHIFT · 破局复盘",
                line1="低维度的死磕叫内耗",
                line2_prefix="跳出来",
                line2_highlight="看清规则",
                line2_suffix="才叫破局",
                footnote="8.3  →  672.6   /   换个维度，重写规则",
                progress_1=p1,
                progress_2=p2,
                progress_3=p3,
                fonts=self.fonts,
                ink_dark=(22, 24, 28),
                ink_muted=(104, 102, 96),
                highlight_bg=(236, 77, 36),   # Industrial Safety Orange
                highlight_fg=(252, 250, 246),
            )

            draw_rubber_stamp_seal(
                overlay,
                cx=728,
                cy=1105,
                text="破 局",
                sub_code="DIM-02",
                angle_deg=-9.0,
                slam_progress=p_stamp,
                font_main=self.fonts["stamp_main"],
                font_sub=self.fonts["stamp_sub"],
                ink_rgb=(236, 77, 36),
            )

        comp = Image.alpha_composite(pil_img, overlay).convert("RGB")
        return np.asarray(comp, dtype=np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["keyframes", "full"], default="keyframes")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--out-dir", type=str, required=True)
    ap.add_argument("--ffmpeg", type=str, default="ffmpeg")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[b004-ATOMS] Device={device} | mode={args.mode} | fps={args.fps}", flush=True)

    t0 = time.time()
    frames_state, meta = simulate_world(fps=args.fps)
    with open(out_dir / "physics_events.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    renderer = VisualAtomsRenderer(1080, 1920, device)

    kf_times = [
        ("kf_01_s01_daylight", 0.35),
        ("kf_02_s01_stall", 2.40),
        ("kf_03_s02_miss", 5.25),
        ("kf_04_s03_curtain", 6.12),
        ("kf_05_s04_blueprint", 7.60),
        ("kf_06_s04_leader", 9.40),
        ("kf_07_s05_roof_cu", 11.40),
        ("kf_08_s06_climax_ws", 14.20),
        ("kf_09_s07_editorial", 18.60),
    ]

    if args.mode == "keyframes":
        tiles = []
        for name, ts in kf_times:
            fi = int(clamp(round(ts * args.fps), 0, len(frames_state) - 1))
            rgb = renderer.render_frame(frames_state[fi])
            im = Image.fromarray(rgb)
            im.save(out_dir / f"{name}.jpg", quality=93)
            thumb = im.resize((360, 640), Image.Resampling.LANCZOS)
            td = ImageDraw.Draw(thumb)
            td.rectangle([0, 608, 360, 640], fill=(18, 20, 24))
            td.text((10, 613), f"{name} (t={ts:.2f}s)", fill=(255, 224, 120))
            tiles.append(thumb)
        sheet = Image.new("RGB", (360 * 3, 640 * 3), (20, 22, 26))
        for i, tb in enumerate(tiles):
            sheet.paste(tb, ((i % 3) * 360, (i // 3) * 640))
        sheet.save(out_dir / "b004_atoms_9frames.jpg", quality=93)
        print(f"[b004-ATOMS] Keyframes & 9-grid saved in {time.time()-t0:.2f}s", flush=True)
        return

    # Full 1080p60 render streaming straight to FFmpeg
    vid_only = out_dir / "b004_video_only.mp4"
    cmd = [
        args.ffmpeg, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", "1080x1920", "-pix_fmt", "rgb24",
        "-r", str(args.fps),
        "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(vid_only),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    kf_map = {int(round(ts * args.fps)): (name, ts) for name, ts in kf_times}
    tiles = []

    for fi, st in enumerate(frames_state):
        rgb = renderer.render_frame(st)
        proc.stdin.write(rgb.tobytes())
        if fi in kf_map:
            name, ts = kf_map[fi]
            im = Image.fromarray(rgb)
            im.save(out_dir / f"{name}.jpg", quality=93)
            thumb = im.resize((360, 640), Image.Resampling.LANCZOS)
            td = ImageDraw.Draw(thumb)
            td.rectangle([0, 608, 360, 640], fill=(18, 20, 24))
            td.text((10, 613), f"{name} (t={ts:.2f}s)", fill=(255, 224, 120))
            tiles.append(thumb)
        if (fi + 1) % 120 == 0 or fi == len(frames_state) - 1:
            print(f"  [render] {fi+1}/{len(frames_state)} ({100*(fi+1)/len(frames_state):.1f}%) elapsed={time.time()-t0:.1f}s", flush=True)

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg exited with code {rc}")

    if len(tiles) == 9:
        sheet = Image.new("RGB", (360 * 3, 640 * 3), (20, 22, 26))
        for i, tb in enumerate(tiles):
            sheet.paste(tb, ((i % 3) * 360, (i // 3) * 640))
        sheet.save(out_dir / "b004_atoms_9frames.jpg", quality=93)

    print(f"[b004-ATOMS] FULL RENDER DONE in {time.time()-t0:.1f}s -> {vid_only}", flush=True)


if __name__ == "__main__":
    main()
