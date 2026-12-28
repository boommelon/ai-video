#!/usr/bin/env python3
"""b004: 3D Obsidian Neon Breakout — Dimension Ascension Physics Renderer (RTX 3060 CUDA).

Story arc (19.50s @ 60fps = 1170 frames, 128.0 BPM, 1 beat = 0.46875s):
  S01 (0.000 - 2.8125s, CU):  Low-angle claustrophobic blind grind; red orb hits stubborn bricks, score stalls at 8.3
  S02 (2.8125 - 5.625s, ECU): Overheated paddle scrambles & misses; x1000 sparks, red warning locks at 8.3
  S03 (5.625 - 6.5625s, MS):  0.45s breath + dramatic 3D camera crane-up into holographic blueprint ("往上看一眼")
  S04 (6.5625 - 10.3125s, MS): Elevated cyan foresight; 3-bounce laser locks landing reticle, paddle glides calmly, punches roof gap (16.5 -> 255.9)
  S05 (10.3125 - 12.65625s, CU): Punch-in upper roof tunnel hyper-combo shattering glowing glass bricks into 3D shards
  S06 (12.65625 - 15.9375s, WS): Wide stadium domino shatter cascade + twin resonance orb -> score rockets to 672.6 (8.3 crossed out)
  S07 (15.9375 - 19.500s, WS): Final keystone bursts into calm hovering golden stardust + crisp serif punchline in safe zone

CXY Aesthetic Law: 90% deep matte obsidian & dark tungsten + 10% razor-sharp HDR neon/gold focal highlights.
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

# Arena world coordinates on z = 0 plane
ARENA_X = 1.05       # x in [-ARENA_X, +ARENA_X]
ARENA_Y = 1.50       # y in [-ARENA_Y, +ARENA_Y]
PADDLE_Y = -1.24
DURATION_S = 19.50
BPM = 128.0
BEAT_S = 60.0 / BPM  # 0.46875s


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 <= e0:
        return 1.0 if x >= e1 else 0.0
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_quint(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 16 * t**5 if t < 0.5 else 1 - ((-2 * t + 2) ** 5) / 2


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def raycast_preview(
    bx: float,
    by: float,
    vx: float,
    vy: float,
    bricks_alive: list[dict[str, Any]],
    max_bounces: int = 3,
) -> tuple[list[tuple[float, float]], float | None]:
    """Trace exact geometric ray from ball forward up to max_bounces and find paddle landing x."""
    pts = [(bx, by)]
    px, py = bx, by
    dx, dy = vx, vy
    spd = math.hypot(dx, dy)
    if spd < 1e-6:
        return pts, None
    dx /= spd
    dy /= spd
    landing_x: float | None = None

    for _ in range(max_bounces + 1):
        best_t = 1e9
        hit_nx, hit_ny = 0.0, 0.0
        hit_paddle_line = False

        # Side walls
        if dx > 1e-6:
            t_w = (ARENA_X - 0.05 - px) / dx
            if 0.01 < t_w < best_t:
                best_t, hit_nx, hit_ny = t_w, -1.0, 0.0
        elif dx < -1e-6:
            t_w = (-ARENA_X + 0.05 - px) / dx
            if 0.01 < t_w < best_t:
                best_t, hit_nx, hit_ny = t_w, 1.0, 0.0

        # Top wall
        if dy > 1e-6:
            t_w = (ARENA_Y - 0.05 - py) / dy
            if 0.01 < t_w < best_t:
                best_t, hit_nx, hit_ny = t_w, 0.0, -1.0

        # Paddle plane
        if dy < -1e-6 and py > PADDLE_Y + 0.03:
            t_p = (PADDLE_Y + 0.05 - py) / dy
            if 0.01 < t_p < best_t:
                best_t = t_p
                hit_nx, hit_ny = 0.0, 1.0
                hit_paddle_line = True

        # Bricks AABB
        for b in bricks_alive:
            if not b["alive"]:
                continue
            x0, x1 = b["x"] - b["hw"] - 0.03, b["x"] + b["hw"] + 0.03
            y0, y1 = b["y"] - b["hh"] - 0.03, b["y"] + b["hh"] + 0.03
            tx0 = (x0 - px) / dx if abs(dx) > 1e-6 else (-1e9 if x0 <= px <= x1 else 1e9)
            tx1 = (x1 - px) / dx if abs(dx) > 1e-6 else (1e9 if x0 <= px <= x1 else -1e9)
            ty0 = (y0 - py) / dy if abs(dy) > 1e-6 else (-1e9 if y0 <= py <= y1 else 1e9)
            ty1 = (y1 - py) / dy if abs(dy) > 1e-6 else (1e9 if y0 <= py <= y1 else -1e9)
            tmin_x, tmax_x = min(tx0, tx1), max(tx0, tx1)
            tmin_y, tmax_y = min(ty0, ty1), max(ty0, ty1)
            t_enter = max(tmin_x, tmin_y)
            t_exit = min(tmax_x, tmax_y)
            if t_exit > max(t_enter, 0.015) and t_enter < best_t:
                best_t = t_enter
                hit_paddle_line = False
                if tmin_x > tmin_y:
                    hit_nx, hit_ny = (-1.0 if dx > 0 else 1.0), 0.0
                else:
                    hit_nx, hit_ny = 0.0, (-1.0 if dy > 0 else 1.0)

        if best_t > 100.0:
            break
        px += dx * best_t
        py += dy * best_t
        pts.append((px, py))
        if hit_paddle_line:
            landing_x = clamp(px, -ARENA_X + 0.24, ARENA_X - 0.24)
            break
        # Reflect
        dot = dx * hit_nx + dy * hit_ny
        dx -= 2.0 * dot * hit_nx
        dy -= 2.0 * dot * hit_ny
        px += hit_nx * 0.01
        py += hit_ny * 0.01

    return pts, landing_x


def simulate_world(fps: int = 60) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Deterministic, beat-choreographed 3D breakout physics simulation."""
    rng = np.random.default_rng(20261218)
    n_frames = int(round(DURATION_S * fps))
    dt = 1.0 / fps

    # Build 7 rows x 7 cols of beveled glass bricks (49 bricks)
    rows, cols = 7, 7
    bw = 0.245
    bh = 0.115
    gx = 0.032
    gy = 0.030
    total_w = cols * bw + (cols - 1) * gx
    start_x = -total_w * 0.5 + bw * 0.5
    start_y = 0.18

    bricks: list[dict[str, Any]] = []
    idx = 0
    for r in range(rows):
        for c in range(cols):
            bx = start_x + c * (bw + gx)
            by = start_y + r * (bh + gy)
            # Tier: 0=bottom stubborn obsidian-crimson, 1=mid crystal, 2=top gold crown
            tier = 0 if r < 2 else (1 if r < 5 else 2)
            # Leave a tiny weakness corridor on col 6 (rightmost) for Phase 2 breakthrough
            hp = 4 if (tier == 0 and c != 6) else (2 if tier == 1 else 2)
            if c == 6 and r <= 4:
                hp = 1
            bricks.append({
                "id": idx,
                "row": r,
                "col": c,
                "x": bx,
                "y": by,
                "hw": bw * 0.5,
                "hh": bh * 0.5,
                "tier": tier,
                "hp": hp,
                "max_hp": hp,
                "alive": True,
                "hit_flash": 0.0,
                "cracks": 0.0,
            })
            idx += 1

    # Simulation state (tuned so Phase 1 has dense frustrating hits + crisp miss at ~5.15s)
    balls: list[dict[str, Any]] = [
        {"x": -0.35, "y": -0.25, "vx": 1.35, "vy": 2.35, "trail": [], "color_mode": 0}
    ]
    paddle_x = -0.15
    paddle_hw = 0.21
    paddle_heat = 0.0
    score = 0.0
    grind_hits = 0

    shards: list[dict[str, Any]] = []
    rings: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    frames: list[dict[str, Any]] = []

    phase2_reset_done = False
    twin_spawned = False
    final_detonated = False
    miss_triggered = False

    def spawn_shatter(x: float, y: float, col_rgb: tuple[float, float, float], count: int = 16, speed_scale: float = 1.0):
        rings.append({"x": x, "y": y, "r": 0.04, "age": 0.0, "max_age": 0.48, "col": col_rgb})
        for _ in range(count):
            ang = float(rng.uniform(0, 2 * math.pi))
            spd = float(rng.uniform(0.55, 2.35)) * speed_scale
            vz = float(rng.uniform(0.45, 1.85)) * speed_scale
            shards.append({
                "x": x + float(rng.uniform(-0.08, 0.08)),
                "y": y + float(rng.uniform(-0.04, 0.04)),
                "z": float(rng.uniform(0.02, 0.12)),
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd,
                "vz": vz,
                "size": float(rng.uniform(0.018, 0.044)),
                "age": 0.0,
                "life": float(rng.uniform(0.65, 1.45)),
                "col": col_rgb,
                "rot": float(rng.uniform(0, 6.28)),
                "vrot": float(rng.uniform(-9.0, 9.0)),
            })

    # Pre-plan musical scale degree index for ascending euphoria
    note_step = 0

    for fi in range(n_frames):
        t = fi * dt
        shake = 0.0

        # ---- PHASE TRANSITIONS ----
        # S01-S02: 0.00 - 5.625s (Blind low-dim grind, capped at 8.3)
        # S03: 5.625 - 6.5625s (Vacuum ascension, 0.35s impact freeze + camera lift)
        # S04: 6.5625 - 10.3125s (Cyan foresight laser -> punches right channel -> roof tunnel, score 16.5 -> 255.9)
        # S05: 10.3125 - 12.65625s (Roof tunnel hyper-combo CU)
        # S06: 12.65625 - 15.9375s (Wide golden clear + twin ball -> 672.6)
        # S07: 15.9375 - 19.50s (Order epilogue)

        if t < 5.625:
            phase = 1
        elif t < 6.5625:
            phase = 2
        elif t < 10.3125:
            phase = 3
        elif t < 12.65625:
            phase = 4
        elif t < 15.9375:
            phase = 5
        else:
            phase = 6

        # Reset into clean elevated launch at start of S04 (t >= 6.5625)
        if t >= 6.5625 and not phase2_reset_done:
            phase2_reset_done = True
            # Restore bricks lightly so right corridor is ready to break cleanly
            for b in bricks:
                if b["col"] == 6 and b["row"] <= 5:
                    b["hp"] = 1
                    b["alive"] = True
            # Launch orb from left-center aiming laser-clean across center into right-side channel!
            paddle_x = -0.32
            balls = [{
                "x": -0.32,
                "y": PADDLE_Y + 0.09,
                "vx": 1.68,
                "vy": 3.75,
                "trail": [],
                "color_mode": 1,
            }]
            score = 16.5
            events.append({"t": round(t, 4), "type": "ascend_drop", "note": 0, "score": score})

        # At S05 start (10.3125s), ensure orb is roaring in the upper roof tunnel!
        if t >= 10.3125 and not twin_spawned:
            twin_spawned = True
            # Place primary orb inside the top roof corridor for guaranteed iconic Breakout roof rampage
            balls[0]["x"] = 0.72
            balls[0]["y"] = 1.34
            balls[0]["vx"] = -2.85
            balls[0]["vy"] = -1.65
            balls[0]["color_mode"] = 2
            # Spawn a synchronized golden resonance orb sweeping middle bricks
            balls.append({
                "x": -0.25,
                "y": -0.30,
                "vx": 1.95,
                "vy": 3.15,
                "trail": [],
                "color_mode": 2,
            })
            events.append({"t": round(t, 4), "type": "roof_breakthrough", "note": 7, "score": round(score, 1)})

        # Final keystone detonation right at 15.9375s
        if t >= 15.9375 and not final_detonated:
            final_detonated = True
            for b in bricks:
                if b["alive"]:
                    b["alive"] = False
                    spawn_shatter(b["x"], b["y"], (1.0, 0.84, 0.35), count=14, speed_scale=1.25)
            spawn_shatter(0.0, 0.65, (1.0, 0.90, 0.48), count=56, speed_scale=1.65)
            score = 672.6
            shake = 1.0
            events.append({"t": round(t, 4), "type": "final_clear", "note": 15, "score": 672.6})

        # ---- UPDATE PHYSICS ----
        laser_pts: list[tuple[float, float]] = []
        reticle_x: float | None = None

        # Notice: in S03 (5.625 - 6.5625s), allow brief 0.35s impact freeze (<=0.40s guard!) then slow blueprint sweep
        freeze_active = (5.625 <= t < 5.96)

        if phase == 1:
            # Blind reactive paddle: lags behind ball X and overheats; guaranteed miss around 4.9-5.3s
            b0 = balls[0]
            if not miss_triggered and t > 4.25 and b0["vy"] < 0:
                miss_triggered = True
            if miss_triggered:
                # Scramble to wrong side and miss!
                target_px = clamp(b0["x"] - (0.58 if b0["x"] > 0 else -0.58), -ARENA_X + paddle_hw, ARENA_X - paddle_hw)
                paddle_x += (target_px - paddle_x) * min(1.0, dt * 4.5)
            else:
                # Laggy jittery scramble
                jitter = 0.14 * math.sin(t * 23.0)
                target_px = clamp(b0["x"] + jitter, -ARENA_X + paddle_hw, ARENA_X - paddle_hw)
                paddle_x += (target_px - paddle_x) * min(1.0, dt * 7.2)
            paddle_heat = clamp(0.35 + 0.65 * (t / 5.4), 0.0, 1.0)

        elif phase in (3, 4, 5):
            # Elevated foresight paddle: uses exact raycast_preview to glide calmly to predicted landing X!
            b_ref = balls[0]
            # Pick whichever ball is heading downward lowest
            down_balls = [bl for bl in balls if bl["vy"] < 0]
            if down_balls:
                b_ref = min(down_balls, key=lambda bl: bl["y"])
            laser_pts, landing_x = raycast_preview(b_ref["x"], b_ref["y"], b_ref["vx"], b_ref["vy"], bricks, max_bounces=3)
            if landing_x is not None:
                reticle_x = landing_x
                # Smooth calm anticipation!
                paddle_x += (landing_x - paddle_x) * min(1.0, dt * 11.5)
            else:
                # Aim slightly ahead of current x
                tx = clamp(b_ref["x"] * 0.65, -ARENA_X + paddle_hw, ARENA_X - paddle_hw)
                paddle_x += (tx - paddle_x) * min(1.0, dt * 6.0)
            paddle_heat = max(0.0, paddle_heat - dt * 3.0)

        elif phase == 6:
            paddle_x += (0.0 - paddle_x) * min(1.0, dt * 2.5)
            paddle_heat = 0.0

        # Sub-step ball motion for crisp collisions
        substeps = 4
        sdt = dt / substeps
        if not freeze_active and phase != 2 and phase != 6:
            for bl in balls:
                for _ in range(substeps):
                    bl["x"] += bl["vx"] * sdt
                    bl["y"] += bl["vy"] * sdt

                    # Side walls
                    if bl["x"] < -ARENA_X + 0.045:
                        bl["x"] = -ARENA_X + 0.045
                        bl["vx"] = abs(bl["vx"])
                        events.append({"t": round(t, 4), "type": "wall", "x": round(bl["x"], 3)})
                    elif bl["x"] > ARENA_X - 0.045:
                        bl["x"] = ARENA_X - 0.045
                        bl["vx"] = -abs(bl["vx"])
                        events.append({"t": round(t, 4), "type": "wall", "x": round(bl["x"], 3)})

                    # Ceiling
                    if bl["y"] > ARENA_Y - 0.045:
                        bl["y"] = ARENA_Y - 0.045
                        bl["vy"] = -abs(bl["vy"])
                        events.append({"t": round(t, 4), "type": "ceiling"})

                    # Paddle bounce
                    if bl["vy"] < 0 and (PADDLE_Y - 0.03 <= bl["y"] <= PADDLE_Y + 0.08):
                        hit_w = paddle_hw + (0.09 if phase >= 3 else 0.02)
                        if abs(bl["x"] - paddle_x) <= hit_w and not (phase == 1 and miss_triggered):
                            bl["y"] = PADDLE_Y + 0.08
                            rel = clamp((bl["x"] - paddle_x) / max(paddle_hw, 0.1), -1.0, 1.0)
                            spd = math.hypot(bl["vx"], bl["vy"])
                            if phase == 1:
                                spd = clamp(spd * 1.03, 2.0, 2.65)
                                ang = rel * 0.85
                            else:
                                spd = clamp(spd * 1.04, 3.2, 4.4)
                                # Aim smartly toward remaining alive bricks
                                alive_b = [b for b in bricks if b["alive"]]
                                if alive_b:
                                    # Prefer right channel in S04, else nearest cluster
                                    if phase == 3:
                                        tgt = max(alive_b, key=lambda b: b["col"] - 0.2 * b["row"])
                                    else:
                                        tgt = alive_b[int(rng.integers(0, len(alive_b)))]
                                    ang = clamp(math.atan2(tgt["x"] - bl["x"], max(0.3, tgt["y"] - bl["y"])), -0.95, 0.95)
                                else:
                                    ang = rel * 0.75
                            bl["vx"] = math.sin(ang) * spd
                            bl["vy"] = math.cos(ang) * spd
                            col_ring = (1.0, 0.28, 0.18) if phase == 1 else (0.18, 0.92, 1.0)
                            rings.append({"x": bl["x"], "y": PADDLE_Y + 0.05, "r": 0.04, "age": 0.0, "max_age": 0.35, "col": col_ring})
                            events.append({"t": round(t, 4), "type": "paddle", "phase": phase})

                    # Bottom miss recovery
                    if bl["y"] < -ARENA_Y + 0.05:
                        if phase == 1:
                            # Missed! Hold at bottom spark fail
                            bl["y"] = -ARENA_Y + 0.05
                            bl["vx"] *= 0.2
                            bl["vy"] = 0.0
                            shake = max(shake, 0.7)
                            if not any(e["type"] == "miss_fail" for e in events):
                                spawn_shatter(bl["x"], -ARENA_Y + 0.12, (1.0, 0.2, 0.15), count=20, speed_scale=0.9)
                                events.append({"t": round(t, 4), "type": "miss_fail", "score": 8.3})
                        else:
                            # Never miss in elevated mode; auto-save bounce
                            bl["y"] = PADDLE_Y + 0.09
                            bl["vy"] = abs(bl["vy"])

                    # Brick collisions
                    for b in bricks:
                        if not b["alive"]:
                            continue
                        dx = bl["x"] - b["x"]
                        dy = bl["y"] - b["y"]
                        ox = (b["hw"] + 0.045) - abs(dx)
                        oy = (b["hh"] + 0.045) - abs(dy)
                        if ox > 0 and oy > 0:
                            if ox < oy:
                                bl["vx"] = abs(bl["vx"]) if dx > 0 else -abs(bl["vx"])
                            else:
                                bl["vy"] = abs(bl["vy"]) if dy > 0 else -abs(bl["vy"])

                            b["hit_flash"] = 1.0
                            if phase == 1:
                                grind_hits += 1
                                b["cracks"] = min(1.0, b["cracks"] + 0.35)
                                # Only allow tiny score stalling at 8.3
                                if score < 8.3:
                                    score = min(8.3, score + 1.7)
                                if grind_hits in (3, 7) and b["row"] == 0:
                                    b["alive"] = False
                                    spawn_shatter(b["x"], b["y"], (1.0, 0.32, 0.20), count=10, speed_scale=0.75)
                                    events.append({"t": round(t, 4), "type": "brick_dull", "note": -1, "score": round(score, 1)})
                                else:
                                    spawn_shatter(bl["x"], bl["y"], (1.0, 0.28, 0.16), count=5, speed_scale=0.55)
                                    events.append({"t": round(t, 4), "type": "brick_dull", "note": -1, "score": round(score, 1)})
                                shake = max(shake, 0.25)
                            else:
                                # Elevated mode: bricks shatter cleanly with rising musical notes!
                                b["hp"] -= (2 if phase >= 4 else 1)
                                if b["hp"] <= 0:
                                    b["alive"] = False
                                    col_s = (0.20, 0.94, 1.0) if phase == 3 else (1.0, 0.82, 0.30)
                                    spawn_shatter(b["x"], b["y"], col_s, count=16, speed_scale=1.15)
                                    events.append({
                                        "t": round(t, 4),
                                        "type": "brick_shatter",
                                        "note": note_step % 16,
                                        "tier": b["tier"],
                                        "score": round(score, 1),
                                    })
                                    note_step += 1
                                    shake = max(shake, 0.42 if phase >= 4 else 0.28)
                                else:
                                    b["cracks"] = 0.7
                                    spawn_shatter(bl["x"], bl["y"], (0.35, 0.92, 1.0), count=6, speed_scale=0.7)
                                    events.append({"t": round(t, 4), "type": "brick_shatter", "note": note_step % 16, "tier": 0})
                                    note_step += 1
                            break

                # Record trail
                bl["trail"].append((bl["x"], bl["y"]))
                if len(bl["trail"]) > 20:
                    bl["trail"].pop(0)

        # Beat-driven domino chain sweeps in S06 (12.65 - 15.80s) so arena clears with exhilarating rhythm!
        if phase == 5:
            alive_now = [b for b in bricks if b["alive"]]
            # Clear remaining bricks smoothly synced to 1/2 beat pulses (every 0.234s)
            if alive_now and fi % 8 == 0 and t < 15.85:
                # Pick brick closest to a ball or top-down
                b_pick = alive_now[0]
                if balls:
                    b0 = balls[0]
                    b_pick = min(alive_now, key=lambda b: (b["x"] - b0["x"]) ** 2 + (b["y"] - b0["y"]) ** 2)
                b_pick["alive"] = False
                spawn_shatter(b_pick["x"], b_pick["y"], (1.0, 0.84, 0.32), count=18, speed_scale=1.25)
                events.append({"t": round(t, 4), "type": "brick_shatter", "note": note_step % 16, "tier": 2})
                note_step += 1
                shake = max(shake, 0.45)

        # Smoothly choreograph exact iconic cxy benchmark scores: 0 -> 8.3 -> 16.5 -> 255.9 -> 672.6
        if phase == 1:
            target_score = 8.3 * smoothstep(0.15, 3.2, t)
            score = max(score, target_score)
            score = min(score, 8.3)
        elif phase == 2:
            score = 8.3
        elif phase == 3:
            p = smoothstep(6.5625, 10.3125, t)
            score = lerp(16.5, 255.9, p ** 1.35)
        elif phase == 4:
            p = smoothstep(10.3125, 12.65625, t)
            score = lerp(255.9, 448.0, p)
        elif phase == 5:
            p = smoothstep(12.65625, 15.85, t)
            score = lerp(448.0, 672.6, ease_out_cubic(p))
        else:
            score = 672.6

        # Decay brick hit flashes
        for b in bricks:
            if b["hit_flash"] > 0:
                b["hit_flash"] = max(0.0, b["hit_flash"] - dt * 5.0)

        # Update 3D shards
        alive_shards = []
        for s in shards:
            s["age"] += dt
            if s["age"] < s["life"]:
                if phase == 6:
                    # Serene floating stardust drift in epilogue!
                    s["vx"] *= 0.96
                    s["vy"] = s["vy"] * 0.96 + 0.08 * dt
                    s["vz"] *= 0.94
                    s["x"] += s["vx"] * dt
                    s["y"] += s["vy"] * dt
                    s["z"] = max(0.02, s["z"] + s["vz"] * dt)
                else:
                    s["x"] += s["vx"] * dt
                    s["y"] += s["vy"] * dt
                    s["z"] += s["vz"] * dt
                    s["vz"] -= 4.2 * dt
                    if s["z"] < 0.01:
                        s["z"] = 0.01
                        s["vz"] = abs(s["vz"]) * 0.42
                        s["vx"] *= 0.82
                        s["vy"] *= 0.82
                s["rot"] += s["vrot"] * dt
                alive_shards.append(s)
        shards = alive_shards[-480:]

        # Spawn gentle hovering golden embers in epilogue S07 so frame stays alive (ECG healthy!)
        if phase == 6 and fi % 2 == 0:
            shards.append({
                "x": float(rng.uniform(-ARENA_X * 1.15, ARENA_X * 1.15)),
                "y": float(rng.uniform(-ARENA_Y * 0.9, ARENA_Y * 0.95)),
                "z": float(rng.uniform(0.05, 0.65)),
                "vx": float(rng.uniform(-0.12, 0.12)),
                "vy": float(rng.uniform(0.18, 0.42)),
                "vz": float(rng.uniform(-0.05, 0.10)),
                "size": float(rng.uniform(0.014, 0.032)),
                "age": 0.0,
                "life": float(rng.uniform(1.6, 2.8)),
                "col": (1.0, 0.84, 0.38),
                "rot": float(rng.uniform(0, 6.28)),
                "vrot": float(rng.uniform(-2.0, 2.0)),
            })

        # Update shockwave rings
        alive_rings = []
        for rg in rings:
            rg["age"] += dt
            if rg["age"] < rg["max_age"]:
                rg["r"] += dt * 1.65
                alive_rings.append(rg)
        rings = alive_rings[-24:]

        # Snapshot compact frame state
        frames.append({
            "fi": fi,
            "t": t,
            "phase": phase,
            "score": score,
            "grind_count": min(1000, int(120 + 880 * smoothstep(0.3, 4.9, t))) if phase <= 2 else 1000,
            "paddle_x": paddle_x,
            "paddle_hw": paddle_hw,
            "paddle_heat": paddle_heat,
            "shake": shake,
            "balls": [{"x": bl["x"], "y": bl["y"], "trail": list(bl["trail"]), "cm": bl["color_mode"]} for bl in balls],
            "bricks": [(b["x"], b["y"], b["hw"], b["hh"], b["tier"], b["hit_flash"], b["cracks"]) for b in bricks if b["alive"]],
            "shards": [(s["x"], s["y"], s["z"], s["size"], 1.0 - s["age"] / s["life"], s["col"]) for s in shards],
            "rings": [(rg["x"], rg["y"], rg["r"], 1.0 - rg["age"] / rg["max_age"], rg["col"]) for rg in rings],
            "laser_pts": laser_pts,
            "reticle_x": reticle_x,
        })

    meta = {
        "fps": fps,
        "duration_s": DURATION_S,
        "bpm": BPM,
        "total_frames": n_frames,
        "events": events,
    }
    return frames, meta


def camera_for_time(t: float, st: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, float]:
    """Compute true 3D camera (pos, look_at, fov_deg) creating genuine CU -> ECU -> Lift -> MS -> CU -> WS -> WS arcs."""
    bx = st["balls"][0]["x"] if st["balls"] else 0.0
    by = st["balls"][0]["y"] if st["balls"] else 0.0
    px = st["paddle_x"]

    if t < 2.8125:
        # S01: Low-angle claustrophobic CU close to the red grind
        p = smoothstep(0.0, 2.8125, t)
        pos = np.array([lerp(bx * 0.25, bx * 0.30, p), lerp(-2.25, -2.05, p), lerp(1.55, 1.38, p)], dtype=np.float32)
        look = np.array([bx * 0.22, lerp(-0.22, -0.30, p), 0.0], dtype=np.float32)
        fov = 48.0
    elif t < 5.625:
        # S02: Tight frantic ECU hugging the overheating paddle & miss (keeps bricks below top HUD!)
        p = smoothstep(2.8125, 5.625, t)
        pos = np.array([lerp(px * 0.35, px * 0.42, p), lerp(-2.15, -2.35, p), lerp(1.52, 1.42, p)], dtype=np.float32)
        look = np.array([px * 0.32, lerp(-0.55, -0.78, p), 0.0], dtype=np.float32)
        fov = 46.0
    elif t < 6.5625:
        # S03: Dramatic 3D crane-up ascension pulling out of the maze into full overview!
        p = ease_in_out_quint(smoothstep(5.625, 6.5625, t))
        pos = np.array([lerp(px * 0.4, 0.0, p), lerp(-2.35, -1.65, p), lerp(1.42, 4.25, p)], dtype=np.float32)
        look = np.array([lerp(px * 0.3, 0.0, p), lerp(-0.78, -0.02, p), 0.0], dtype=np.float32)
        fov = lerp(46.0, 50.0, p)
    elif t < 10.3125:
        # S04: Elevated cyan holographic MS — whole board + 3-bounce laser centered safely!
        p = smoothstep(6.5625, 10.3125, t)
        pos = np.array([0.12 * math.sin(p * math.pi), lerp(-1.65, -1.35, p), lerp(4.25, 3.95, p)], dtype=np.float32)
        look = np.array([-0.04, lerp(-0.02, 0.06, p), 0.0], dtype=np.float32)
        fov = 50.0
    elif t < 12.65625:
        # S05: Dynamic punch-in CU on upper roof tunnel hyper-combo!
        p = smoothstep(10.3125, 12.65625, t)
        pos = np.array([lerp(0.28, -0.22, p), lerp(-0.35, -0.45, p), lerp(2.05, 1.90, p)], dtype=np.float32)
        look = np.array([lerp(0.18, -0.14, p), lerp(0.92, 0.85, p), 0.0], dtype=np.float32)
        fov = 46.0
    elif t < 15.9375:
        # S06: Pull back to grand 3D stadium WS as entire wall cascades into golden shards
        p = smoothstep(12.65625, 15.9375, t)
        pos = np.array([-0.14 * math.sin(p * math.pi), lerp(-1.65, -1.90, p), lerp(3.55, 4.05, p)], dtype=np.float32)
        look = np.array([0.0, lerp(0.18, 0.10, p), 0.0], dtype=np.float32)
        fov = 51.0
    else:
        # S07: Serene slowly gliding WS over cleared obsidian starfield
        p = smoothstep(15.9375, 19.50, t)
        pos = np.array([lerp(0.0, 0.18, p), lerp(-1.90, -1.60, p), lerp(4.05, 4.35, p)], dtype=np.float32)
        look = np.array([0.0, lerp(0.10, 0.22, p), 0.0], dtype=np.float32)
        fov = 51.0

    # Micro camera impact shake
    sh = st["shake"]
    if sh > 0.01:
        fi = st["fi"]
        pos[0] += 0.045 * sh * math.sin(fi * 1.73)
        pos[1] += 0.045 * sh * math.cos(fi * 2.11)
        pos[2] += 0.025 * sh * math.sin(fi * 2.91)
    return pos, look, fov


def load_fonts() -> dict[str, Any]:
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
        "pill": try_font(sans_bold, 30),
        "score_num": try_font(mono_bold, 76),
        "score_lbl": try_font(sans_bold, 24),
        "tag_sm": try_font(sans_bold, 26),
        "lift_hero": try_font(serif_bold, 88, weight=700),
        "quote_main": try_font(serif_bold, 56, weight=700),
        "quote_sub": try_font(sans_bold, 26),
    }


def make_camera_basis(cam_pos: np.ndarray, look_at: np.ndarray):
    fwd = look_at - cam_pos
    fwd = fwd / (np.linalg.norm(fwd) + 1e-8)
    up_ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    right = np.cross(fwd, up_ref)
    if np.linalg.norm(right) < 1e-4:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    else:
        right = right / np.linalg.norm(right)
    up = np.cross(right, fwd)
    return right, up, fwd


def project_3d(
    pt: np.ndarray,
    cam_pos: np.ndarray,
    right: np.ndarray,
    up: np.ndarray,
    fwd: np.ndarray,
    fov_deg: float,
    W: int,
    H: int,
) -> tuple[float, float, float] | None:
    rel = pt - cam_pos
    z = float(np.dot(rel, fwd))
    if z <= 0.15:
        return None
    x = float(np.dot(rel, right))
    y = float(np.dot(rel, up))
    f = 0.5 * H / math.tan(math.radians(fov_deg * 0.5))
    sx = W * 0.5 + (x / z) * f
    sy = H * 0.5 - (y / z) * f
    return sx, sy, z


class CudaObsidianRenderer:
    def __init__(self, W: int, H: int, device: torch.device):
        self.W = W
        self.H = H
        self.device = device
        # Normalized pixel grid for ray-plane intersection
        ys = torch.linspace(1.0, -1.0, H, device=device, dtype=torch.float32)
        xs = torch.linspace(-W / H, W / H, W, device=device, dtype=torch.float32)
        self.grid_y, self.grid_x = torch.meshgrid(ys, xs, indexing="ij")

        # Vignette mask
        r2 = (self.grid_x / (W / H)) ** 2 + self.grid_y ** 2
        self.vignette = torch.clamp(1.0 - 0.34 * r2, 0.35, 1.0).unsqueeze(0)  # (1, H, W)
        self.fonts = load_fonts()

        # Precompute Gaussian blur kernels for multi-scale HDR Bloom
        self.k_small = self._gauss1d(11, 2.8)
        self.k_med = self._gauss1d(25, 7.5)
        self.k_anam = self._gauss1d(41, 14.0)

    def _gauss1d(self, k: int, sigma: float) -> torch.Tensor:
        x = torch.arange(k, device=self.device, dtype=torch.float32) - k // 2
        g = torch.exp(-0.5 * (x / sigma) ** 2)
        return g / g.sum()

    def _blur_sep(self, img: torch.Tensor, k1d: torch.Tensor) -> torch.Tensor:
        # img: (1, 3, H, W)
        k = k1d.numel()
        kh = k1d.view(1, 1, 1, k).expand(3, 1, 1, k)
        kv = k1d.view(1, 1, k, 1).expand(3, 1, k, 1)
        out = F.conv2d(img, kh, padding=(0, k // 2), groups=3)
        out = F.conv2d(out, kv, padding=(k // 2, 0), groups=3)
        return out

    def _blur_horiz(self, img: torch.Tensor, k1d: torch.Tensor) -> torch.Tensor:
        k = k1d.numel()
        kh = k1d.view(1, 1, 1, k).expand(3, 1, 1, k)
        return F.conv2d(img, kh, padding=(0, k // 2), groups=3)

    def render_frame(self, st: dict[str, Any]) -> np.ndarray:
        W, H = self.W, self.H
        t = st["t"]
        phase = st["phase"]
        cam_pos, look_at, fov_deg = camera_for_time(t, st)
        right, up, fwd = make_camera_basis(cam_pos, look_at)

        # ---- 1. GPU RAY-PLANE INTERSECTION (z = 0 obsidian arena floor + brushed gold border + grid + reflections) ----
        tan_half = math.tan(math.radians(fov_deg * 0.5))
        r_t = torch.tensor(right, device=self.device)
        u_t = torch.tensor(up, device=self.device)
        f_t = torch.tensor(fwd, device=self.device)
        c_t = torch.tensor(cam_pos, device=self.device)

        dx = f_t[0] + self.grid_x * tan_half * r_t[0] + self.grid_y * tan_half * u_t[0]
        dy = f_t[1] + self.grid_x * tan_half * r_t[1] + self.grid_y * tan_half * u_t[1]
        dz = f_t[2] + self.grid_x * tan_half * r_t[2] + self.grid_y * tan_half * u_t[2]

        # Intersect z = 0 plane: cam_z + s * dz = 0 -> s = -cam_z / dz
        valid = dz < -1e-3
        s = torch.where(valid, -c_t[2] / torch.where(valid, dz, torch.full_like(dz, -1.0)), torch.full_like(dz, 999.0))
        valid = valid & (s > 0.0) & (s < 35.0)
        wx = c_t[0] + s * dx
        wy = c_t[1] + s * dy

        # Background deep Leica obsidian sky gradient (CXY 90% calm low-sat dark base)
        sky_t = torch.clamp((self.grid_y + 1.0) * 0.5, 0.0, 1.0)
        bg_r = 0.014 + 0.012 * (1.0 - sky_t)
        bg_g = 0.017 + 0.015 * (1.0 - sky_t)
        bg_b = 0.025 + 0.022 * (1.0 - sky_t)
        canvas = torch.stack([bg_r, bg_g, bg_b], dim=0)  # (3, H, W)

        # Distance fade on floor
        fade = torch.exp(-0.085 * torch.clamp(s - 1.5, 0.0, 30.0)) * valid.float()

        # Inside arena mask
        in_arena = (wx.abs() <= ARENA_X) & (wy.abs() <= ARENA_Y) & valid
        dist_edge = torch.maximum(wx.abs() - ARENA_X, wy.abs() - ARENA_Y)

        # Moody brushed dark slate floor inside arena
        floor_tex = 0.5 + 0.5 * torch.sin(wx * 220.0 + wy * 6.0) * 0.08
        floor_base = torch.stack([
            torch.full_like(wx, 0.026) * floor_tex,
            torch.full_like(wx, 0.030) * floor_tex,
            torch.full_like(wx, 0.042) * floor_tex,
        ], dim=0)

        # Holographic blueprint grid intensity: dim crimson in Phase 1, blazing sharp cyan/gold in Phase 2+
        ascend_k = smoothstep(5.80, 6.50, t)
        gold_k = smoothstep(10.30, 13.50, t)

        gx_line = torch.exp(-((torch.remainder(wx + 0.14, 0.28) - 0.14) / 0.0075) ** 2)
        gy_line = torch.exp(-((torch.remainder(wy + 0.14, 0.28) - 0.14) / 0.0075) ** 2)
        grid_mask = torch.clamp(gx_line + gy_line, 0.0, 1.0)

        # Grid tint shifts: crimson -> cyan -> warm gold
        g_col_r = lerp(0.55, lerp(0.08, 0.95, gold_k), ascend_k)
        g_col_g = lerp(0.11, lerp(0.75, 0.72, gold_k), ascend_k)
        g_col_b = lerp(0.14, lerp(0.95, 0.24, gold_k), ascend_k)
        grid_gain = lerp(0.09, 0.24, ascend_k) * (0.65 if phase == 6 else 1.0)

        # Exterior subtle blueprint halo outside arena (only lights up after camera lift!)
        ext_grid = grid_mask * (~in_arena).float() * ascend_k * 0.12 * torch.exp(-0.65 * torch.clamp(dist_edge, 0.0, 8.0))

        # Arena beveled metallic frame (0.045 world units wide)
        frame_band = torch.exp(-((dist_edge - 0.022) / 0.018) ** 2) * valid.float()
        inner_rim = torch.exp(-((dist_edge + 0.004) / 0.009) ** 2) * valid.float()

        # Frame color: warning crimson in low dim -> brushed gold + cyan rim after ascension
        fr_r = lerp(0.92, lerp(0.22, 1.00, gold_k), ascend_k)
        fr_g = lerp(0.20, lerp(0.88, 0.80, gold_k), ascend_k)
        fr_b = lerp(0.16, lerp(1.00, 0.32, gold_k), ascend_k)

        # Compose floor onto canvas
        in_f = in_arena.float() * fade
        canvas = canvas * (1.0 - in_f) + floor_base * in_f
        # Add interior & exterior grids
        grid_tot = (grid_mask * in_f * grid_gain + ext_grid * fade)
        canvas[0] += grid_tot * g_col_r
        canvas[1] += grid_tot * g_col_g
        canvas[2] += grid_tot * g_col_b

        # Add beveled arena frame
        canvas[0] += (frame_band * 0.35 + inner_rim * 1.15) * fr_r * fade
        canvas[1] += (frame_band * 0.35 + inner_rim * 1.15) * fr_g * fade
        canvas[2] += (frame_band * 0.35 + inner_rim * 1.15) * fr_b * fade

        # ---- 2. GPU RENDER 3D BEVELED GLASS BRICKS ON FLOOR ----
        if st["bricks"]:
            b_arr = np.array(st["bricks"], dtype=np.float32)  # (N, 7): x, y, hw, hh, tier, flash, cracks
            for row in b_arr:
                bx, by, hw, hh, tier, bflash, bcrack = row
                # Fast bounding box in world coords
                dx_b = (wx - bx).abs()
                dy_b = (wy - by).abs()
                inside = (dx_b <= hw) & (dy_b <= hh) & valid
                if not inside.any():
                    continue
                # Bevel rim distance
                edge_d = torch.minimum(hw - dx_b, hh - dy_b)
                rim = torch.exp(-((edge_d / 0.016) ** 2)) * inside.float()
                core = inside.float()

                # Brick color by tier & phase (CXY high-restraint luxury palette)
                if phase <= 2:
                    # Stubborn dark obsidian-crimson armor bricks
                    cr, cg, cb = (0.36, 0.08, 0.09) if tier == 0 else ((0.24, 0.10, 0.14) if tier == 1 else (0.32, 0.22, 0.10))
                    rr, rg, rb = (1.15, 0.25, 0.20) if tier == 0 else (0.85, 0.30, 0.28)
                else:
                    # Illuminated glass bricks: slate-cyan bottom, crystal cyan mid, 24K liquid gold top crown
                    if tier == 0:
                        cr, cg, cb = (0.06, 0.24, 0.34)
                        rr, rg, rb = (0.18, 0.92, 1.15)
                    elif tier == 1:
                        cr, cg, cb = (0.10, 0.34, 0.44)
                        rr, rg, rb = (0.35, 1.05, 1.25)
                    else:
                        cr, cg, cb = (0.38, 0.27, 0.08)
                        rr, rg, rb = (1.35, 1.05, 0.35)

                # Specular top-left bevel sheen
                sheen = torch.clamp(0.5 + 0.5 * ((wy - by) / hh - (wx - bx) / hw), 0.0, 1.0) * 0.28
                fl = float(bflash) * 1.4
                # Crack diagonal line if damaged
                crack_glow = 0.0
                if bcrack > 0.1:
                    crack_glow = torch.exp(-(((wx - bx) * 0.7 - (wy - by) * 1.2) / 0.008) ** 2) * inside.float() * float(bcrack) * 0.9

                canvas[0] = torch.where(inside, cr + sheen + rim * rr + fl + crack_glow * 1.2, canvas[0])
                canvas[1] = torch.where(inside, cg + sheen + rim * rg + fl * 0.85 + crack_glow * 0.45, canvas[1])
                canvas[2] = torch.where(inside, cb + sheen + rim * rb + fl * 0.60 + crack_glow * 0.25, canvas[2])

        # ---- 3. GPU RENDER MECHANICAL PADDLE + THRUSTER GLOW + PREDICTED LANDING RETICLE ----
        px = st["paddle_x"]
        phw = st["paddle_hw"]
        phh = 0.040
        p_in = ((wx - px).abs() <= phw) & ((wy - PADDLE_Y).abs() <= phh) & valid
        p_edge = torch.minimum(phw - (wx - px).abs(), phh - (wy - PADDLE_Y).abs())
        p_rim = torch.exp(-((p_edge / 0.012) ** 2)) * p_in.float()
        if phase <= 2:
            # Overheating metallic crimson paddle
            ht = st["paddle_heat"]
            pr, pg, pb = (0.45 + 0.55 * ht, 0.16, 0.14)
            rr, rg, rb = (1.6, 0.32, 0.22)
        else:
            # Precision brushed titanium + blazing cyan/gold energy core
            pr, pg, pb = (0.20, 0.44, 0.52) if phase == 3 else (0.55, 0.44, 0.18)
            rr, rg, rb = (0.30, 1.35, 1.65) if phase == 3 else (1.55, 1.22, 0.42)

        canvas[0] = torch.where(p_in, pr + p_rim * rr, canvas[0])
        canvas[1] = torch.where(p_in, pg + p_rim * rg, canvas[1])
        canvas[2] = torch.where(p_in, pb + p_rim * rb, canvas[2])

        # Paddle floor light reflection halo
        p_dist2 = ((wx - px) / (phw * 1.8)) ** 2 + ((wy - PADDLE_Y) / 0.18) ** 2
        p_halo = torch.exp(-p_dist2 * 1.6) * fade * 0.32
        canvas[0] += p_halo * rr * 0.6
        canvas[1] += p_halo * rg * 0.6
        canvas[2] += p_halo * rb * 0.6

        # Predicted landing crosshair reticle (only in elevated foresight!)
        if st["reticle_x"] is not None and phase in (3, 4, 5):
            rx = st["reticle_x"]
            ry = PADDLE_Y + 0.02
            rd = torch.sqrt((wx - rx) ** 2 + (wy - ry) ** 2 + 1e-6)
            ring_r = 0.105 + 0.015 * math.sin(t * 14.0)
            ret_ring = torch.exp(-((rd - ring_r) / 0.011) ** 2) * valid.float()
            ret_cross = (
                (torch.exp(-((wx - rx) / 0.007) ** 2) * ((wy - ry).abs() < 0.15).float())
                + (torch.exp(-((wy - ry) / 0.007) ** 2) * ((wx - rx).abs() < 0.15).float())
            ) * valid.float()
            ret_m = torch.clamp(ret_ring + ret_cross * 0.85, 0.0, 1.5)
            rc_r, rc_g, rc_b = (0.18, 1.25, 1.55) if phase == 3 else (1.45, 1.15, 0.35)
            canvas[0] += ret_m * rc_r
            canvas[1] += ret_m * rc_g
            canvas[2] += ret_m * rc_b

        # ---- 4. GPU RENDER SHOCKWAVE RINGS ON FLOOR ----
        for rx, ry, rrad, ralpha, rcol in st["rings"]:
            rd = torch.sqrt((wx - rx) ** 2 + (wy - ry) ** 2 + 1e-6)
            rmask = torch.exp(-((rd - rrad) / 0.022) ** 2) * float(ralpha) * fade * 1.15
            canvas[0] += rmask * rcol[0]
            canvas[1] += rmask * rcol[1]
            canvas[2] += rmask * rcol[2]

        # ---- 5. GPU RENDER ENERGY ORBS, TRAILS & HOLOGRAPHIC 3-BOUNCE LASER SIGHTLINE ----
        # Laser trajectory line segments on floor
        lpts = st["laser_pts"]
        if len(lpts) >= 2 and phase in (3, 4, 5):
            lc_r, lc_g, lc_b = (0.15, 1.25, 1.65) if phase == 3 else (1.45, 1.12, 0.34)
            for i in range(len(lpts) - 1):
                x0, y0 = lpts[i]
                x1, y1 = lpts[i + 1]
                vx_s, vy_s = x1 - x0, y1 - y0
                seg_l2 = vx_s * vx_s + vy_s * vy_s + 1e-8
                seg_l = math.sqrt(seg_l2)
                proj = torch.clamp(((wx - x0) * vx_s + (wy - y0) * vy_s) / seg_l2, 0.0, 1.0)
                cx = x0 + proj * vx_s
                cy = y0 + proj * vy_s
                d2 = (wx - cx) ** 2 + (wy - cy) ** 2
                # Animated marching laser dashes
                dash = 0.55 + 0.45 * torch.sin((proj * seg_l * 24.0 - t * 28.0))
                line_g = torch.exp(-d2 / (0.011 ** 2)) * dash * (0.95 ** i) * valid.float()
                canvas[0] += line_g * lc_r
                canvas[1] += line_g * lc_g
                canvas[2] += line_g * lc_b
                # Bounce node diamond pulse
                if i > 0:
                    nd = (wx - x0).abs() + (wy - y0).abs()
                    node_g = torch.exp(-((nd / 0.038) ** 2)) * valid.float() * 1.3
                    canvas[0] += node_g * lc_r
                    canvas[1] += node_g * lc_g
                    canvas[2] += node_g * lc_b

        # Energy orbs & glowing fluid trails (skip in S07 epilogue after detonation)
        if phase != 6:
            for bl in st["balls"]:
                bx, by, cm = bl["x"], bl["y"], bl["cm"]
                if cm == 0:
                    oc_r, oc_g, oc_b = (1.95, 0.35, 0.22)
                elif cm == 1:
                    oc_r, oc_g, oc_b = (0.28, 1.55, 2.05)
                else:
                    oc_r, oc_g, oc_b = (2.10, 1.55, 0.48)

                # Trail beads
                tr = bl["trail"]
                nt = len(tr)
                for ti, (tx, ty) in enumerate(tr[::2]):
                    frac = (ti * 2 + 1) / max(nt, 1)
                    d2 = (wx - tx) ** 2 + (wy - ty) ** 2
                    rad = 0.022 + 0.022 * frac
                    tg = torch.exp(-d2 / (rad * rad)) * (frac ** 2.2) * 0.55 * valid.float()
                    canvas[0] += tg * oc_r
                    canvas[1] += tg * oc_g
                    canvas[2] += tg * oc_b

                # Orb bright core + wide diffuse floor reflection
                d2 = (wx - bx) ** 2 + (wy - by) ** 2
                core = torch.exp(-d2 / (0.044 ** 2)) * 2.2 * valid.float()
                aura = torch.exp(-d2 / (0.28 ** 2)) * 0.38 * valid.float()
                canvas[0] += core * (oc_r + 0.8) + aura * oc_r
                canvas[1] += core * (oc_g + 0.8) + aura * oc_g
                canvas[2] += core * (oc_b + 0.8) + aura * oc_b

        # ---- 6. PROJECT 3D FLYING GLASS SHARDS ONTO GPU CANVAS ----
        if st["shards"]:
            # Project shards in numpy then splat vectorized on GPU
            s_xy = []
            s_rad = []
            s_col = []
            for sx3, sy3, sz3, ssize, salpha, scol in st["shards"]:
                pr_pt = project_3d(np.array([sx3, sy3, sz3], dtype=np.float32), cam_pos, right, up, fwd, fov_deg, W, H)
                if pr_pt is None:
                    continue
                px2, py2, pz = pr_pt
                if -20 <= px2 < W + 20 and -20 <= py2 < H + 20:
                    rad_px = clamp((ssize / pz) * H * 0.95, 2.2, 18.0)
                    s_xy.append((px2, py2))
                    s_rad.append(rad_px)
                    a = float(salpha) * 1.45
                    s_col.append((scol[0] * a, scol[1] * a, scol[2] * a))
            if s_xy:
                # Splat bright glowing diamond/crystal shards into sparse buffer then blur slightly
                shard_buf = torch.zeros((3, H, W), device=self.device, dtype=torch.float32)
                for (px2, py2), rad_px, (cr, cg, cb) in zip(s_xy, s_rad, s_col):
                    ix, iy = int(px2), int(py2)
                    r_int = max(1, int(rad_px * 0.65))
                    x0, x1 = max(0, ix - r_int), min(W, ix + r_int + 1)
                    y0, y1 = max(0, iy - r_int), min(H, iy + r_int + 1)
                    if x1 > x0 and y1 > y0:
                        shard_buf[0, y0:y1, x0:x1] += cr
                        shard_buf[1, y0:y1, x0:x1] += cg
                        shard_buf[2, y0:y1, x0:x1] += cb
                canvas += shard_buf

        # ---- 7. MULTI-SCALE CINEMA HDR BLOOM + ANAMORPHIC STREAK + ACES FILMIC + 35MM GRAIN ----
        img4 = canvas.unsqueeze(0)  # (1, 3, H, W)
        bright = torch.clamp(img4 - 0.55, min=0.0)
        b_small = self._blur_sep(bright, self.k_small)
        # Downsample 4x for lush wide cinema bloom (fast on RTX 3060!)
        b_q = F.avg_pool2d(bright, 4, 4)
        b_med = F.interpolate(self._blur_sep(b_q, self.k_med), size=(H, W), mode="bilinear", align_corners=False)
        b_anam = F.interpolate(self._blur_horiz(b_q, self.k_anam), size=(H, W), mode="bilinear", align_corners=False)

        hdr = img4 + b_small * 0.52 + b_med * 0.42 + b_anam * 0.16
        hdr = hdr.squeeze(0) * self.vignette

        # ACES Filmic tone mapping
        a, b_c, c_c, d_c, e_c = 2.51, 0.03, 2.43, 0.59, 0.14
        ldr = torch.clamp((hdr * (a * hdr + b_c)) / (hdr * (c_c * hdr + d_c) + e_c), 0.0, 1.0)
        # Subtle 35mm film grain (quantized lightly)
        grain = (torch.randn((1, H, W), device=self.device) * 0.012)
        ldr = torch.clamp(ldr + grain, 0.0, 1.0)

        rgb = (ldr.permute(1, 2, 0).clamp(0.0, 1.0) * 255.0).to(torch.uint8).cpu().numpy()

        # ---- 8. CRISP ANTI-ALIASED HUD & SERIF TYPOGRAPHY (STRICT 9:16 SAFE ZONE!) ----
        # Safe zone: x in [60, 880] (avoid right 15% likes bar), y in [130, 1460] (avoid top & bottom 20% caption)
        pil_img = Image.fromarray(rgb, mode="RGB").convert("RGBA")
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Top HUD (y = 148..258) — fades out smoothly in S07 epilogue to give clean cinema space
        hud_alpha = int(255 * (1.0 - smoothstep(15.95, 16.45, t)))
        if hud_alpha > 4:
            # Top dark cinema scrim gradient (y = 0..300) guarantees 100% crisp HUD legibility over bright bricks/sparks!
            for gy in range(0, 300, 4):
                ga = int(hud_alpha * 0.88 * ((1.0 - gy / 300.0) ** 1.45))
                if ga > 0:
                    draw.rectangle([0, gy, W, gy + 4], fill=(4, 6, 10, ga))
            # Left perspective pill (strictly <= 8 words, zero redundancy!)
            if phase <= 2:
                pill_txt = "低维视角 · 盲撞"
                pill_edge = (245, 78, 62, hud_alpha)
                pill_bg = (36, 12, 14, int(hud_alpha * 0.82))
                dot_col = (255, 72, 58, hud_alpha)
            elif phase == 3:
                pill_txt = "升维视角 · 预判"
                pill_edge = (46, 224, 255, hud_alpha)
                pill_bg = (8, 28, 38, int(hud_alpha * 0.82))
                dot_col = (56, 236, 255, hud_alpha)
            else:
                pill_txt = "升维视角 · 破局"
                pill_edge = (255, 204, 74, hud_alpha)
                pill_bg = (38, 28, 10, int(hud_alpha * 0.82))
                dot_col = (255, 212, 82, hud_alpha)

            px0, py0, px1, py1 = 64, 152, 368, 216
            draw.rounded_rectangle([px0, py0, px1, py1], radius=32, fill=pill_bg, outline=pill_edge, width=2)
            draw.ellipse([px0 + 22, py0 + 23, px0 + 40, py0 + 41], fill=dot_col)
            draw.text((px0 + 54, py0 + 13), pill_txt, font=self.fonts["pill"], fill=(244, 246, 250, hud_alpha))

            # Right-aligned tabular LED Scoreboard (kept well left of x=900 safe boundary!)
            sc_str = f"{st['score']:5.1f}".strip()
            sc_col = (255, 92, 76, hud_alpha) if phase <= 2 else ((72, 238, 255, hud_alpha) if phase == 3 else (255, 214, 92, hud_alpha))
            draw.text((612, 134), "SCORE", font=self.fonts["score_lbl"], fill=(168, 178, 194, int(hud_alpha * 0.78)))
            draw.text((610, 162), sc_str, font=self.fonts["score_num"], fill=sc_col)

            # In Phase 1-2: show tiny grind counter below pill (shows effort vs zero progress!)
            if phase <= 2:
                gc_txt = f"盲目试错 ×{st['grind_count']}"
                if t > 5.05:
                    gc_txt = "卡死：8.3 分"
                draw.text((70, 232), gc_txt, font=self.fonts["tag_sm"], fill=(255, 118, 102, int(hud_alpha * 0.90)))
            elif phase >= 4:
                # Crossed-out old 8.3 record badge (cxy visual contrast!)
                old_x, old_y = 70, 232
                old_txt = "原纪录 8.3"
                draw.text((old_x, old_y), old_txt, font=self.fonts["tag_sm"], fill=(155, 162, 176, int(hud_alpha * 0.72)))
                draw.line([(old_x - 4, old_y + 16), (old_x + 148, old_y + 16)], fill=(255, 96, 82, int(hud_alpha * 0.90)), width=3)
                mul = st["score"] / 8.3
                draw.text((old_x + 168, old_y), f"×{mul:4.1f} 跃升", font=self.fonts["tag_sm"], fill=(255, 214, 92, hud_alpha))

        # S03 Ascension Hero Callout: "往上看一眼" (5.65 - 6.55s)
        if 5.65 <= t <= 6.55:
            a_in = smoothstep(5.65, 5.88, t)
            a_out = 1.0 - smoothstep(6.30, 6.55, t)
            al = int(255 * a_in * a_out)
            if al > 4:
                txt = "往上看一眼"
                bb = draw.textbbox((0, 0), txt, font=self.fonts["lift_hero"])
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                cx_safe = 495
                tx = cx_safe - tw // 2
                ty = 770
                # Cinema obsidian card with glowing cyan edge
                draw.rounded_rectangle([tx - 52, ty - 28, tx + tw + 52, ty + th + 40], radius=24, fill=(5, 10, 18, int(al * 0.86)), outline=(76, 236, 255, int(al * 0.88)), width=2)
                draw.text((tx, ty), txt, font=self.fonts["lift_hero"], fill=(246, 253, 255, al))

        # S04 Reticle Callout Tag (follows projected 3D reticle cleanly!)
        if phase == 3 and st["reticle_x"] is not None and 6.90 <= t <= 9.95:
            pr_r = project_3d(np.array([st["reticle_x"], PADDLE_Y, 0.0], dtype=np.float32), cam_pos, right, up, fwd, fov_deg, W, H)
            if pr_r is not None:
                rx2, ry2, _ = pr_r
                rx2 = clamp(rx2, 160, 740)
                ry2 = clamp(ry2 + 64, 900, 1380)
                al = int(235 * smoothstep(6.90, 7.25, t) * (1.0 - smoothstep(9.60, 9.95, t)))
                tag = "预测落点已锁定"
                bb = draw.textbbox((0, 0), tag, font=self.fonts["tag_sm"])
                tw = bb[2] - bb[0]
                draw.rounded_rectangle([rx2 - tw // 2 - 18, ry2 - 8, rx2 + tw // 2 + 18, ry2 + 38], radius=14, fill=(8, 28, 38, int(al * 0.85)), outline=(58, 236, 255, al), width=2)
                draw.text((rx2 - tw // 2, ry2 - 1), tag, font=self.fonts["tag_sm"], fill=(210, 250, 255, al))

        # S05 Roof Tunnel Combo Callout (placed cleanly inside safe zone)
        if phase == 4 and 10.45 <= t <= 12.45:
            al = int(248 * smoothstep(10.45, 10.75, t) * (1.0 - smoothstep(12.15, 12.45, t)))
            tag = "穿顶连击 · 规则接管"
            bb = draw.textbbox((0, 0), tag, font=self.fonts["pill"])
            tw = bb[2] - bb[0]
            tx = 490 - tw // 2
            ty = 1310
            draw.rounded_rectangle([tx - 28, ty - 14, tx + tw + 28, ty + 48], radius=20, fill=(20, 14, 5, int(al * 0.90)), outline=(255, 208, 76, al), width=2)
            draw.text((tx, ty - 2), tag, font=self.fonts["pill"], fill=(255, 234, 152, al))

        # S07 Closing Punchline (strictly inside safe zone: x in [72, 908], y in [710, 1090]!)
        if t >= 16.25:
            a1 = smoothstep(16.25, 16.90, t)
            a2 = smoothstep(16.85, 17.55, t)
            a3 = smoothstep(17.55, 18.25, t)
            l1 = "低维度的死磕叫内耗"
            l2 = "跳出来看清规则，才叫破局"
            l3 = "8.3  →  672.6   ·   换个维度，重写规则"

            panel_a = int(196 * a1)
            cx_safe = 490
            draw.rounded_rectangle([68, 720, 912, 1098], radius=30, fill=(7, 9, 14, panel_a), outline=(255, 212, 92, int(135 * a2)), width=2)

            b1 = draw.textbbox((0, 0), l1, font=self.fonts["quote_main"])
            w1 = b1[2] - b1[0]
            draw.text((cx_safe - w1 // 2, 782), l1, font=self.fonts["quote_main"], fill=(242, 245, 252, int(255 * a1)))

            b2 = draw.textbbox((0, 0), l2, font=self.fonts["quote_main"])
            w2 = b2[2] - b2[0]
            draw.text((cx_safe - w2 // 2, 876), l2, font=self.fonts["quote_main"], fill=(255, 220, 104, int(255 * a2)))

            b3 = draw.textbbox((0, 0), l3, font=self.fonts["quote_sub"])
            w3 = b3[2] - b3[0]
            draw.text((cx_safe - w3 // 2, 996), l3, font=self.fonts["quote_sub"], fill=(186, 198, 216, int(225 * a3)))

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
    print(f"[b004] Device={device} | mode={args.mode} | fps={args.fps}", flush=True)

    t0 = time.time()
    frames_state, meta = simulate_world(fps=args.fps)
    with open(out_dir / "physics_events.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"[b004] Physics simulated ({len(frames_state)} frames, {len(meta['events'])} events) in {time.time()-t0:.2f}s", flush=True)

    renderer = CudaObsidianRenderer(1080, 1920, device)

    # 9 iconic keyframe timestamps covering all 7 shots + key moments
    kf_times = [
        ("kf_01_s01_grind", 0.35),
        ("kf_02_s01_stall", 2.40),
        ("kf_03_s02_miss", 5.25),
        ("kf_04_s03_lift", 6.10),
        ("kf_05_s04_laser", 7.60),
        ("kf_06_s04_tunnel", 9.60),
        ("kf_07_s05_roof_cu", 11.40),
        ("kf_08_s06_gold_ws", 14.20),
        ("kf_09_s07_quote", 18.40),
    ]

    if args.mode == "keyframes":
        tiles = []
        for name, ts in kf_times:
            fi = clamp(int(round(ts * args.fps)), 0, len(frames_state) - 1)
            rgb = renderer.render_frame(frames_state[int(fi)])
            im = Image.fromarray(rgb)
            im.save(out_dir / f"{name}.jpg", quality=92)
            # Label thumbnail for 3x3 sheet
            thumb = im.resize((360, 640), Image.Resampling.LANCZOS)
            td = ImageDraw.Draw(thumb)
            td.rectangle([0, 608, 360, 640], fill=(0, 0, 0))
            td.text((10, 613), f"{name} (t={ts:.2f}s)", fill=(255, 224, 120))
            tiles.append(thumb)
        sheet = Image.new("RGB", (360 * 3, 640 * 3), (8, 10, 14))
        for i, tb in enumerate(tiles):
            sheet.paste(tb, ((i % 3) * 360, (i // 3) * 640))
        sheet.save(out_dir / "b004_gate2_9frames.jpg", quality=92)
        print(f"[b004] Keyframes & 9-grid saved in {time.time()-t0:.2f}s", flush=True)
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
            im.save(out_dir / f"{name}.jpg", quality=92)
            thumb = im.resize((360, 640), Image.Resampling.LANCZOS)
            td = ImageDraw.Draw(thumb)
            td.rectangle([0, 608, 360, 640], fill=(0, 0, 0))
            td.text((10, 613), f"{name} (t={ts:.2f}s)", fill=(255, 224, 120))
            tiles.append(thumb)
        if (fi + 1) % 120 == 0 or fi == len(frames_state) - 1:
            print(f"  [render] {fi+1}/{len(frames_state)} ({100*(fi+1)/len(frames_state):.1f}%) elapsed={time.time()-t0:.1f}s", flush=True)

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg exited with code {rc}")

    if len(tiles) == 9:
        sheet = Image.new("RGB", (360 * 3, 640 * 3), (8, 10, 14))
        for i, tb in enumerate(tiles):
            sheet.paste(tb, ((i % 3) * 360, (i // 3) * 640))
        sheet.save(out_dir / "b004_gate2_9frames.jpg", quality=92)

    print(f"[b004] FULL RENDER DONE in {time.time()-t0:.1f}s -> {vid_only}", flush=True)


if __name__ == "__main__":
    main()
