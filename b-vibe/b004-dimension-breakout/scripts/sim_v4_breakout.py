#!/usr/bin/env python3
"""True 240Hz deterministic 2D Breakout physics simulator for b004 v4 (Clear Story Edition).

Produces exact frame-by-frame trajectories + brick states + exact contact events JSON
so BOTH Remotion visuals and FFmpeg foley/BGM mixer share ONE 100%-honest source of truth!
"""
from __future__ import annotations

import json
import math
from pathlib import Path

FPS = 60
DURATION_S = 20.0
TOTAL_FRAMES = int(FPS * DURATION_S)  # 1200 frames
SUBSTEPS = 4
DT = 1.0 / (FPS * SUBSTEPS)

# Board coordinates (single unmistakable arena)
BW, BH = 820.0, 980.0
BALL_R = 20.0
PADDLE_Y = 860.0
PADDLE_W = 190.0
PADDLE_H = 44.0

# 5 cols x 4 rows on LEFT side (x=28..628), leaving a HUGE unmistakable 192px RIGHT GAP (x=628..820)!
COLS, ROWS = 5, 4
BRICK_W, BRICK_H = 112.0, 56.0
GAP_X, GAP_Y = 8.0, 10.0
WALL_LEFT = 28.0
WALL_TOP = 160.0


def init_bricks():
    bricks = []
    # row 0 = top (yellow), row 1 = cobalt, row 2 = tangerine, row 3 = armored iron-black bottom row!
    palette = ["yellow", "cobalt", "tangerine", "iron"]
    for r in range(ROWS):
        for c in range(COLS):
            bricks.append({
                "id": r * COLS + c,
                "row": r,
                "col": c,
                "x": WALL_LEFT + c * (BRICK_W + GAP_X),
                "y": WALL_TOP + r * (BRICK_H + GAP_Y),
                "w": BRICK_W,
                "h": BRICK_H,
                "color": palette[r],
                "iron": (r == 3),
                "alive": True,
                "cracks": 0,
            })
    return bricks


def reflect_circle_rect(bx, by, vx, vy, r, rx, ry, rw, rh):
    cx = max(rx, min(bx, rx + rw))
    cy = max(ry, min(by, ry + rh))
    dx = bx - cx
    dy = by - cy
    dist2 = dx * dx + dy * dy
    if dist2 > r * r:
        return False, bx, by, vx, vy
    # Choose push axis
    overlap_l = (bx + r) - rx
    overlap_r = (rx + rw) - (bx - r)
    overlap_t = (by + r) - ry
    overlap_b = (ry + rh) - (by - r)
    min_ov = min(overlap_l, overlap_r, overlap_t, overlap_b)
    if min_ov == overlap_l:
        bx = rx - r - 0.5
        vx = -abs(vx)
    elif min_ov == overlap_r:
        bx = rx + rw + r + 0.5
        vx = abs(vx)
    elif min_ov == overlap_t:
        by = ry - r - 0.5
        vy = -abs(vy)
    else:
        by = ry + rh + r + 0.5
        vy = abs(vy)
    return True, bx, by, vx, vy


def run_sim():
    bricks = init_bricks()
    events = []
    frames = []

    # ---- ACT 1 (0.00 - 5.20s): Honest blind front-wall grind -> stalls at 8.3 -> misses! ----
    bx, by = 290.0, 815.0
    vx, vy = -175.0, -730.0
    px = 290.0
    score = 0.0
    clang_count = 0
    missed_t = None
    act1_end_f = int(5.20 * FPS)
    act2_end_f = int(7.20 * FPS)
    act3_end_f = int(15.60 * FPS)
    collapse_triggered = False

    # Soft brick break tracking for Act 3 -> target total 672.6 cleanly!
    soft_bricks_total = sum(1 for b in bricks if not b["iron"])  # 15
    soft_broken = 0
    score_per_soft = 40.0  # 15 * 40 = 600; 8.3 + 600 + 64.3 (iron collapse) = 672.6!
    iron_collapsed_t = None

    for fi in range(TOTAL_FRAMES):
        t = fi / FPS

        if fi < act1_end_f:
            phase = 1
            for _ in range(SUBSTEPS):
                if missed_t is not None:
                    bx += vx * DT
                    by += vy * DT
                    continue
                bx += vx * DT
                by += vy * DT
                # Walls
                if bx - BALL_R < 0:
                    bx = BALL_R; vx = abs(vx)
                    events.append({"t": round(t, 4), "type": "wall"})
                elif bx + BALL_R > BW:
                    bx = BW - BALL_R; vx = -abs(vx)
                    events.append({"t": round(t, 4), "type": "wall"})
                if by - BALL_R < 0:
                    by = BALL_R; vy = abs(vy)
                    events.append({"t": round(t, 4), "type": "wall"})

                # Brick collisions (iron wall bounces relentlessly!)
                for b in bricks:
                    if not b["alive"]:
                        continue
                    hit, bx, by, vx, vy = reflect_circle_rect(bx, by, vx, vy, BALL_R, b["x"], b["y"], b["w"], b["h"])
                    if hit:
                        clang_count += 1
                        b["cracks"] = min(2, b["cracks"] + 1)
                        # Speed up slightly to feel frantic, still stalls at 8.3!
                        if clang_count == 1:
                            score = 2.1
                        elif clang_count == 2:
                            score = 5.4
                        else:
                            score = 8.3
                        # On 3rd or 4th hit, aim slightly steeper toward the right corner so player misses honestly!
                        if clang_count == 4:
                            vx = 415.0
                            vy = 760.0
                        else:
                            vx *= 1.07
                            vy = max(720.0, abs(vy) * 1.04) * (1 if vy > 0 else -1)
                        events.append({"t": round(t, 4), "type": "iron_clang", "score": round(score, 1), "x": round(bx, 1), "y": round(by, 1), "bid": b["id"]})
                        break

                # Paddle reactive chase (lags slightly; can't reach steep 4th ball!)
                max_spd = 360.0 if clang_count < 4 else 145.0
                target_px = max(PADDLE_W / 2 + 12, min(BW - PADDLE_W / 2 - 12, bx))
                dx = target_px - px
                step = max(-max_spd * DT, min(max_spd * DT, dx))
                px += step

                # Paddle bounce
                if vy > 0 and (PADDLE_Y - PADDLE_H / 2 <= by + BALL_R <= PADDLE_Y + PADDLE_H / 2):
                    if abs(bx - px) <= PADDLE_W / 2 + BALL_R * 0.65:
                        by = PADDLE_Y - PADDLE_H / 2 - BALL_R - 1
                        rel = (bx - px) / (PADDLE_W / 2)
                        vy = -max(740.0, abs(vy))
                        vx = rel * 240.0 + (85.0 if clang_count % 2 == 0 else -85.0)
                        events.append({"t": round(t, 4), "type": "paddle_hit", "x": round(bx, 1), "y": round(by, 1)})

                if by > BH - 25:
                    missed_t = t
                    events.append({"t": round(t, 4), "type": "miss_fail", "score": 8.3, "x": round(bx, 1), "y": round(by, 1)})

        elif fi == act1_end_f:
            # Enter Act 2 FREEZE & GAP SPOTLIGHT (5.20 - 7.20s)
            phase = 2
            events.append({"t": round(t, 4), "type": "slash_freeze", "score": 8.3})
            # Reset bricks' iron cracks subtly visible, park ball calmly above paddle for Act 3 launch
        elif fi < act2_end_f:
            phase = 2
            # Hold dramatically on the exact moment of realization
        elif fi == act2_end_f:
            phase = 3
            # Launch clean surgical bank shot straight UP the open right gap (x=728)!
            px = 695.0
            bx, by = 728.0, PADDLE_Y - PADDLE_H / 2 - BALL_R - 4
            vx, vy = 22.0, -1080.0
            entered_roof = False
            events.append({"t": round(t, 4), "type": "gap_launch", "score": round(score, 1), "x": round(bx, 1), "y": round(by, 1)})
        elif fi < act3_end_f:
            phase = 3
            # Cool shades paddle slides calmly back to lounge center!
            px += (410.0 - px) * 0.032
            if not collapse_triggered:
                for _ in range(SUBSTEPS):
                    bx += vx * DT
                    by += vy * DT

                    # Detect entry into the empty roof corridor behind the wall!
                    if not entered_roof and by < 118.0:
                        entered_roof = True
                        # Ricochet neatly left-and-down across the vulnerable roof bricks!
                        vx = -520.0
                        vy = 320.0
                        events.append({"t": round(t, 4), "type": "roof_entered", "x": round(bx, 1), "y": round(by, 1)})

                    # Walls
                    if bx - BALL_R < 0:
                        bx = BALL_R; vx = abs(vx)
                        events.append({"t": round(t, 4), "type": "wall"})
                    elif bx + BALL_R > BW:
                        bx = BW - BALL_R; vx = -abs(vx)
                        events.append({"t": round(t, 4), "type": "wall"})
                    if by - BALL_R < 0:
                        by = BALL_R; vy = abs(vy)
                        events.append({"t": round(t, 4), "type": "ceiling"})

                    # Classic Breakout roof trap: once behind the wall, bounce cleanly on top of iron floor!
                    if entered_roof and by + BALL_R > 358.0:
                        by = 358.0 - BALL_R
                        vy = -abs(vy)
                        # Slight steer toward remaining soft bricks so every bounce hits gold!
                        alive_soft = [b for b in bricks if b["alive"] and not b["iron"]]
                        if alive_soft:
                            tgt = alive_soft[0]
                            tx = tgt["x"] + tgt["w"] / 2
                            vx = max(-760.0, min(760.0, (tx - bx) * 2.8))
                            if abs(vx) < 260:
                                vx = 340.0 if bx < BW / 2 else -340.0

                    # Check win: all 15 upper soft bricks shattered -> entire iron wall loses support & collapses!
                    alive_soft = [b for b in bricks if b["alive"] and not b["iron"]]
                    if not alive_soft and not collapse_triggered:
                        collapse_triggered = True
                        iron_collapsed_t = t
                        for b in bricks:
                            if b["iron"]:
                                b["alive"] = False
                        score = 672.6
                        events.append({"t": round(t, 4), "type": "iron_collapse_boom", "score": 672.6, "x": 328.0, "y": 364.0})
                        break

                    for b in bricks:
                        if not b["alive"] or (entered_roof and b["iron"]):
                            continue
                        hit, bx, by, vx, vy = reflect_circle_rect(bx, by, vx, vy, BALL_R, b["x"], b["y"], b["w"], b["h"])
                        if hit:
                            if not b["iron"]:
                                b["alive"] = False
                                soft_broken += 1
                                score = round(8.3 + soft_broken * score_per_soft, 1)
                                # Crisp snappy bounce keeping high energy inside roof pocket!
                                spd = math.hypot(vx, vy)
                                target_spd = 760.0 + soft_broken * 42.0
                                sc = target_spd / max(1.0, spd)
                                vx *= sc
                                vy *= sc
                                if abs(vx) < 220:
                                    vx = 360.0 if (bx < BW / 2) else -360.0
                                events.append({
                                    "t": round(t, 4),
                                    "type": "brick_pop",
                                    "score": score,
                                    "x": round(b["x"] + b["w"] / 2, 1),
                                    "y": round(b["y"] + b["h"] / 2, 1),
                                    "color": b["color"],
                                    "bid": b["id"],
                                    "combo": soft_broken,
                                })
                            break

                # Gentle pacing magnet only after t=11.0s so last few bricks pop before 14.3s!
                if entered_roof and t >= 10.6 and not collapse_triggered:
                    alive_soft = [b for b in bricks if b["alive"] and not b["iron"]]
                    if alive_soft:
                        tgt = alive_soft[0]
                        tx, ty = tgt["x"] + tgt["w"] / 2, tgt["y"] + tgt["h"] / 2
                        d = math.hypot(tx - bx, ty - by)
                        if d > 1:
                            pull = 0.22
                            vx = vx * (1 - pull) + ((tx - bx) / d * 1080.0) * pull
                            vy = vy * (1 - pull) + ((ty - by) / d * 1080.0) * pull
            else:
                bx += vx * 0.004
                by += vy * 0.004
                bx = max(BALL_R + 40, min(BW - BALL_R - 40, bx))
                by = max(BALL_R + 40, min(360.0, by))
        else:
            phase = 4

        alive_mask = "".join("1" if b["alive"] else "0" for b in bricks)
        cracks_str = "".join(str(b["cracks"]) for b in bricks)
        frames.append([round(bx, 1), round(by, 1), round(px, 1), round(score, 1), phase, alive_mask, cracks_str])

    summary = {
        "fps": FPS,
        "duration_s": DURATION_S,
        "board_w": BW,
        "board_h": BH,
        "ball_r": BALL_R,
        "paddle_y": PADDLE_Y,
        "paddle_w": PADDLE_W,
        "paddle_h": PADDLE_H,
        "bricks_init": init_bricks(),
        "missed_t": round(missed_t, 4) if missed_t else None,
        "iron_collapsed_t": round(iron_collapsed_t, 4) if iron_collapsed_t else None,
        "soft_broken": soft_broken,
        "final_score": round(score, 1),
        "events": events,
        "frames": frames,
    }
    out = Path("/home/runner/assistant-home/work/ai-video/b-vibe/b004-dimension-breakout/comic-remotion/src/v4/simData.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    print(f"[sim-v4] Wrote {out}")
    print(f"  Act1 clangs={clang_count} | missed_t={missed_t} | Act3 soft_broken={soft_broken}/{soft_bricks_total} | iron_collapsed_t={iron_collapsed_t} | final_score={score}")
    for e in events:
        if e["type"] in ("iron_clang", "miss_fail", "slash_freeze", "gap_launch", "brick_pop", "iron_collapse_boom"):
            print("  EVT", e)


if __name__ == "__main__":
    run_sim()
