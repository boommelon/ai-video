#!/usr/bin/env python3
"""
b002 · 《凌晨 3 点，当你试图强行关掉脑子里的焦虑开关》 (V2 灵动跳脱精修版)
V5.1 刀① 波普矢量角色动画 (skia-python) · 9:16 竖屏 · 128 BPM · 22.5s (675 frames)
灵动升级:
  - 真实抛物线弹跳挤压拉伸 (起跳拉长 / 落地压扁 / 触角二次甩动)
  - 打破网格队列，16只怪兽独立相位与轨迹沸腾弹跳
  - 漫画放射速度线 / 飞溅星星粒子 / 漂浮音符涂鸦 / 眨眼偷瞄微表情
  - Act 2 拍扁前阴影压顶 + 瞳孔地震预备动作 (Anticipation)
  - Act 5 扯被子惯性波浪 + Act 6 怪兽地鼠式依次探头变暖夜灯 + 绵羊星尘尾迹
"""
import argparse
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import skia

# ---- 基础参数与 128 BPM 声画共时钟 ----
W, H = 1080, 1920
FPS = 30
BPM = 128.0
BEAT = 60.0 / BPM  # 0.46875 s
DURATION = 48 * BEAT  # 22.500 s (12 bars)
TOTAL_FRAMES = int(round(DURATION * FPS))  # 675 frames

ROOT = Path(__file__).resolve().parent
FONT_CN_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_LATIN_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FFMPEG = "/home/runner/bin/ffmpeg"

TF_CN = skia.Typeface.MakeFromFile(FONT_CN_PATH, 2)
TF_LATIN = skia.Typeface.MakeFromFile(FONT_LATIN_PATH, 0)
assert TF_CN is not None, "Failed to load NotoSansCJK-Bold.ttc"

# ---- 波普调色板 ----
def C(hex_str, alpha=255):
    h = hex_str.lstrip("#")
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(alpha))

INK = C("#14121D")
CREAM = C("#FFF4D2")
CREAM_WARM = C("#FFF0C2")
CORAL = C("#FF4D6D")
YELLOW = C("#FFD23F")
MINT = C("#2EE59D")
PURPLE = C("#9B5DE5")
ORANGE = C("#FF8A2B")
CYAN = C("#38BDF8")
WARM_GLOW = C("#FFE58F")
BLUSH = C("#FF8FA3")
WHITE = C("#FFFFFF")

MONSTER_COLORS = [CORAL, YELLOW, MINT, PURPLE, ORANGE, CYAN]

# ---- 数学与弹性曲线工具 ----
def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)

def lerp(a, b, t):
    return a + (b - a) * t

def ease_out_back(t, s=2.1):
    t = clamp(t)
    t -= 1.0
    return t * t * ((s + 1.0) * t + s) + 1.0

def ease_out_elastic(t):
    t = clamp(t)
    if t in (0.0, 1.0):
        return t
    return (2.0 ** (-10.0 * t)) * math.sin((t * 10.0 - 0.75) * (2.0 * math.pi / 3.0)) + 1.0

def ease_out_cubic(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3

def ease_in_out_cubic(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2

def beat_kick(t, sharpness=6.5):
    phase = (t / BEAT) % 1.0
    return math.exp(-phase * sharpness)

def bounce_physics(phase):
    """输入 0..1 周期，返回 (高度 0..1, squash_x, squash_y)"""
    p = phase % 1.0
    # 抛物线跳跃 + 落地瞬间压扁 + 起跳瞬间拉长
    h = 4.0 * p * (1.0 - p)  # 0 at 0/1, 1 at 0.5
    if p < 0.16:
        # 落地压扁蓄力
        u = math.sin((p / 0.16) * math.pi)
        return 0.0, 1.0 + 0.24 * u, 1.0 - 0.20 * u
    else:
        # 空中拉长 -> 顶点微圆 -> 下落拉长
        u = (p - 0.16) / 0.84
        air_h = 4.0 * u * (1.0 - u)
        vel = abs(1.0 - 2.0 * u)  # 0 at apex, 1 at takeoff/landing
        return air_h, 1.0 - 0.15 * vel, 1.0 + 0.18 * vel

def pulse_at(t, t0, dur=0.38):
    if t < t0 or t > t0 + dur:
        return 0.0
    u = (t - t0) / dur
    return math.sin(u * math.pi) * math.exp(-u * 1.9)

def stroke_paint(width=8.0, color=INK):
    p = skia.Paint(Color=color, AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=width)
    p.setStrokeJoin(skia.Paint.kRound_Join)
    p.setStrokeCap(skia.Paint.kRound_Cap)
    return p

def fill_paint(color):
    return skia.Paint(Color=color, AntiAlias=True, Style=skia.Paint.kFill_Style)

def draw_text_centered(canvas, text, cx, cy, size, color=INK, tf=None, stroke_w=0, stroke_c=INK):
    font = skia.Font(tf or TF_CN, size)
    w = font.measureText(text)
    metrics = font.getMetrics()
    baseline = cy - (metrics.fAscent + metrics.fDescent) / 2.0
    x = cx - w / 2.0
    if stroke_w > 0:
        canvas.drawString(text, x, baseline, font, stroke_paint(stroke_w, stroke_c))
    canvas.drawString(text, x, baseline, font, fill_paint(color))
    return w

def draw_pop_pill(canvas, cx, cy, text, bg_color=CREAM, text_color=INK, font_size=44, pad_x=34, pad_y=20, shadow=10, rot=0.0):
    font = skia.Font(TF_CN, font_size)
    tw = font.measureText(text)
    w = tw + pad_x * 2
    h = font_size + pad_y * 2
    canvas.save()
    canvas.translate(cx, cy)
    if rot:
        canvas.rotate(rot)
    rect = skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h)
    srect = skia.Rect.MakeXYWH(-w / 2 + shadow, -h / 2 + shadow, w, h)
    canvas.drawRoundRect(srect, h / 2, h / 2, fill_paint(INK))
    canvas.drawRoundRect(rect, h / 2, h / 2, fill_paint(bg_color))
    canvas.drawRoundRect(rect, h / 2, h / 2, stroke_paint(7, INK))
    draw_text_centered(canvas, text, 0, 0, font_size, text_color)
    canvas.restore()

def draw_speech_bubble(canvas, cx, cy, text, bg_color=WHITE, font_size=40, scale=1.0, rot=0.0, tail_dir="down"):
    if scale <= 0.02:
        return
    font = skia.Font(TF_CN, font_size)
    tw = font.measureText(text)
    w = tw + 60
    h = font_size + 42
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(rot)
    canvas.scale(scale, scale)
    srect = skia.Rect.MakeXYWH(-w / 2 + 10, -h / 2 + 12, w, h)
    canvas.drawRoundRect(srect, 28, 28, fill_paint(INK))
    rect = skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h)
    canvas.drawRoundRect(rect, 28, 28, fill_paint(bg_color))
    canvas.drawRoundRect(rect, 28, 28, stroke_paint(7, INK))
    tail = skia.Path()
    if tail_dir == "down":
        tail.moveTo(-18, h / 2 - 4); tail.lineTo(0, h / 2 + 26); tail.lineTo(18, h / 2 - 4)
    else:
        tail.moveTo(-18, -h / 2 + 4); tail.lineTo(0, -h / 2 - 26); tail.lineTo(18, -h / 2 + 4)
    canvas.drawPath(tail, fill_paint(bg_color))
    canvas.drawPath(tail, stroke_paint(7, INK))
    patch = skia.Rect.MakeXYWH(-22, h / 2 - 12 if tail_dir == "down" else -h / 2 + 2, 44, 12)
    canvas.drawRect(patch, fill_paint(bg_color))
    draw_text_centered(canvas, text, 0, 0, font_size, INK)
    canvas.restore()

def draw_four_star(canvas, cx, cy, r, color, rot=0.0):
    canvas.save()
    canvas.translate(cx, cy)
    if rot:
        canvas.rotate(rot)
    p = skia.Path()
    p.moveTo(0, -r); p.quadTo(0, 0, r, 0)
    p.quadTo(0, 0, 0, r); p.quadTo(0, 0, -r, 0)
    p.quadTo(0, 0, 0, -r); p.close()
    canvas.drawPath(p, fill_paint(color))
    canvas.restore()

# ---- 漫画放射速度线 & 飞溅涂鸦粒子 ----
def draw_action_rays(canvas, cx, cy, intensity, color=YELLOW, count=18):
    if intensity <= 0.02:
        return
    p = stroke_paint(5.0, skia.Color(
        skia.ColorGetR(color), skia.ColorGetG(color), skia.ColorGetB(color), int(155 * intensity)
    ))
    for i in range(count):
        ang = (i / count) * 2.0 * math.pi + 0.15
        r0 = 260 + (i % 3) * 70
        r1 = 560 + (i % 2) * 260 * intensity
        canvas.drawLine(
            cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
            cx + math.cos(ang) * r1, cy + math.sin(ang) * r1, p
        )

def draw_spark_burst(canvas, cx, cy, t, t0, dur=0.55, count=8, color=YELLOW):
    """撞击瞬间向四周飞溅的卡通小星星和圆点"""
    if t < t0 or t > t0 + dur:
        return
    u = (t - t0) / dur
    alpha = int(clamp(1.0 - u) * 255)
    for i in range(count):
        ang = (i / count) * 2.0 * math.pi + 0.3
        dist = ease_out_cubic(u) * (170 + (i % 3) * 75)
        px = cx + math.cos(ang) * dist
        py = cy + math.sin(ang) * dist + u * u * 65  # 轻微重力下坠
        rad = (1.0 - u * 0.65) * (20 if i % 2 == 0 else 12)
        c = skia.Color(skia.ColorGetR(color), skia.ColorGetG(color), skia.ColorGetB(color), alpha)
        if i % 2 == 0:
            draw_four_star(canvas, px, py, rad, c, rot=u * 140 + i * 30)
        else:
            canvas.drawCircle(px, py, rad * 0.65, fill_paint(c))

def draw_floating_music_notes(canvas, t, intensity=1.0):
    """Act 4 蹦迪阶段空中跃动的波普音符与闪电"""
    if intensity <= 0.05:
        return
    notes = [
        (130, 580, "♪", YELLOW, 0.0), (855, 620, "♫", MINT, 1.2),
        (145, 1120, "♫", CYAN, 2.5), (840, 1080, "♪", CORAL, 3.8),
        (480, 460, "⚡", YELLOW, 0.7), (760, 420, "♪", PURPLE, 2.0),
    ]
    for nx, ny, sym, col, ph in notes:
        bob = math.sin(t * 7.0 + ph) * 24
        rot = math.sin(t * 5.0 + ph) * 22
        sc = (0.85 + 0.25 * beat_kick(t, 6.0)) * intensity
        canvas.save()
        canvas.translate(nx, ny + bob)
        canvas.rotate(rot)
        canvas.scale(sc, sc)
        draw_text_centered(canvas, sym, 0, 0, 56, col, tf=TF_LATIN, stroke_w=8, stroke_c=INK)
        canvas.restore()

# ---- 背景舞台：深夜波普卧室 + 动态呼吸月光 + 迪斯科微闪 ----
def draw_background(canvas, t, calm_mix=0.0, chaos_level=0.0):
    kick = beat_kick(t, 7.0)
    top_c = C("#1B254F") if calm_mix < 0.5 else C("#11162F")
    bot_c = C("#263570") if calm_mix < 0.5 else C("#1C254A")
    if chaos_level > 0.15:
        # 跟着节拍迪斯科红紫脉冲
        disco = 0.5 + 0.5 * math.sin((t / BEAT) * math.pi)
        r_b = int(clamp(chaos_level) * (48 + disco * 34))
        b_b = int(clamp(chaos_level) * (25 * (1.0 - disco)))
        top_c = skia.Color(27 + r_b, 26, 74 + b_b)
        bot_c = skia.Color(42 + r_b, 34, 98 + b_b)

    shader = skia.GradientShader.MakeLinear([(0, 0), (0, H)], [top_c, bot_c])
    canvas.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=shader))

    # 斜窗月光束（轻微随节拍摇曳）
    sway = math.sin(t * 1.4) * 18 * (1.0 - calm_mix)
    beam = skia.Path()
    beam.moveTo(0, 120 + sway)
    beam.lineTo(680 + sway, 0)
    beam.lineTo(W, 820 - sway)
    beam.lineTo(0, 1320 - sway)
    beam.close()
    beam_alpha = int(lerp(26 + kick * 8, 14, calm_mix))
    canvas.drawPath(beam, fill_paint(skia.Color(255, 244, 210, beam_alpha)))

    # 波普半调网点纹理（随节拍弹跳缩放）
    dot_alpha = int(lerp(30, 16, calm_mix))
    dp = fill_paint(skia.Color(255, 244, 210, dot_alpha))
    step = 64
    r_dot = 4.0 + kick * 2.8 * (1.0 - calm_mix)
    for row, y in enumerate(range(40, H, step)):
        ox = (row % 2) * (step // 2)
        for x in range(ox, W, step):
            canvas.drawCircle(x, y, r_dot, dp)

    # 漂浮四芒星装饰（旋转闪烁）
    stars = [(140, 320, 20, 0.0), (850, 290, 24, 1.3), (120, 1380, 18, 2.1), (860, 1250, 22, 3.4), (790, 560, 16, 0.8)]
    for sx, sy, sr, ph in stars:
        tw = 0.65 + 0.35 * math.sin(t * 4.2 + ph)
        draw_four_star(canvas, sx, sy, sr * tw, C("#FFE58F", int(190 + 60 * calm_mix)), rot=math.sin(t * 2.0 + ph) * 25)

# ---- 角色 1：欠揍大眼「立即入睡」拨动开关 ----
def draw_sleep_switch(canvas, cx, cy, knob_pos=0.0, scale=1.0, rot=0.0, mood="smug", squash=0.0, t=0.0, look_x=0.0, look_y=0.0):
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(rot)
    sx = scale * (1.0 + squash * 0.16)
    sy = scale * (1.0 - squash * 0.14)
    canvas.scale(sx, sy)

    sw, sh = 560, 260
    r = sh / 2.0
    canvas.drawRoundRect(skia.Rect.MakeXYWH(-sw / 2 + 16, -sh / 2 + 20, sw, sh), r, r, fill_paint(INK))
    canvas.drawRoundRect(skia.Rect.MakeXYWH(-sw / 2, -sh / 2, sw, sh), r, r, fill_paint(CREAM))
    canvas.drawRoundRect(skia.Rect.MakeXYWH(-sw / 2, -sh / 2, sw, sh), r, r, stroke_paint(10, INK))

    iw, ih = sw - 46, sh - 46
    ir = ih / 2.0
    slot_c = CORAL if knob_pos < 0.55 else MINT
    canvas.drawRoundRect(skia.Rect.MakeXYWH(-iw / 2, -ih / 2, iw, ih), ir, ir, fill_paint(slot_c))
    canvas.drawRoundRect(skia.Rect.MakeXYWH(-iw / 2, -ih / 2, iw, ih), ir, ir, stroke_paint(8, INK))

    if knob_pos < 0.5:
        draw_text_centered(canvas, "入睡", 118, 0, 54, INK)
    else:
        draw_text_centered(canvas, "休想", -118, 0, 54, INK)

    kx = lerp(-iw / 2 + ir + 6, iw / 2 - ir - 6, knob_pos)
    kr = ir - 10
    canvas.save()
    canvas.translate(kx, 0)
    canvas.drawCircle(8, 10, kr, fill_paint(INK))
    knob_c = YELLOW if mood != "panic" else C("#FFE066")
    canvas.drawCircle(0, 0, kr, fill_paint(knob_c))
    canvas.drawCircle(0, 0, kr, stroke_paint(9, INK))
    hp = skia.Path()
    hp.addArc(skia.Rect.MakeXYWH(-kr + 18, -kr + 18, (kr - 18) * 2, (kr - 18) * 2), 205, 55)
    canvas.drawPath(hp, stroke_paint(8, WHITE))

    # 周期性灵动眨眼
    blink = (t % 2.1) > 1.98 and mood == "smug"
    eye_y = -12
    for ex in (-30, 30):
        if blink:
            canvas.drawLine(ex - 20, eye_y, ex + 20, eye_y, stroke_paint(7, INK))
            continue
        canvas.drawCircle(ex, eye_y, 24, fill_paint(WHITE))
        canvas.drawCircle(ex, eye_y, 24, stroke_paint(6, INK))
        if mood == "smug":
            px = ex + 6 + look_x * 6 + math.sin(t * 4.5) * 3
            py = eye_y + look_y * 6
            canvas.drawCircle(px, py, 10, fill_paint(INK))
            canvas.drawCircle(px - 3, py - 3, 3.5, fill_paint(WHITE))
            lid = skia.Rect.MakeXYWH(ex - 26, eye_y - 26, 52, 20)
            canvas.drawRect(lid, fill_paint(knob_c))
            canvas.drawLine(ex - 25, eye_y - 6, ex + 25, eye_y - 6, stroke_paint(6, INK))
        elif mood == "strained":
            p1 = skia.Path()
            if ex < 0:
                p1.moveTo(ex - 12, eye_y - 10); p1.lineTo(ex + 10, eye_y); p1.lineTo(ex - 12, eye_y + 10)
            else:
                p1.moveTo(ex + 12, eye_y - 10); p1.lineTo(ex - 10, eye_y); p1.lineTo(ex + 12, eye_y + 10)
            canvas.drawCircle(ex, eye_y, 24, fill_paint(knob_c))
            canvas.drawPath(p1, stroke_paint(7, INK))
        else:  # panic 瞳孔震颤
            canvas.drawCircle(ex + math.sin(t * 45) * 2.5, eye_y + math.cos(t * 50) * 2.5, 6.5, fill_paint(INK))

    # 惊恐冷汗滴
    if mood == "panic":
        sweat = skia.Path()
        sy_off = (t * 60) % 28
        sweat.moveTo(76, -42 + sy_off)
        sweat.quadTo(88, -20 + sy_off, 76, -12 + sy_off)
        sweat.quadTo(64, -20 + sy_off, 76, -42 + sy_off)
        canvas.drawPath(sweat, fill_paint(CYAN))
        canvas.drawPath(sweat, stroke_paint(4, INK))

    mp = skia.Path()
    if mood == "smug":
        mp.moveTo(-24, 34); mp.quadTo(0, 56 + math.sin(t * 6) * 4, 30, 24)
        canvas.drawPath(mp, stroke_paint(7, INK))
    elif mood == "strained":
        mp.moveTo(-22, 36); mp.lineTo(-10, 28); mp.lineTo(0, 38); mp.lineTo(10, 28); mp.lineTo(22, 36)
        canvas.drawPath(mp, stroke_paint(7, INK))
    else:
        canvas.drawOval(skia.Rect.MakeXYWH(-18, 22, 36, 30), fill_paint(CORAL))
        canvas.drawOval(skia.Rect.MakeXYWH(-18, 22, 36, 30), stroke_paint(6, INK))

    canvas.restore()
    canvas.restore()

# ---- 角色 2：波普史莱姆焦虑小怪兽（带二次甩动触角 + 惊恐/蹦迪/夜灯全态） ----
def draw_monster(canvas, cx, cy, r=78, color=CORAL, mood="cheeky", squash_x=1.0, squash_y=1.0, rot=0.0, t=0.0, seed=0, glow=0.0, hair_lag=0.0):
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(rot)
    canvas.scale(squash_x, squash_y)

    if glow > 0.01:
        g_shader = skia.GradientShader.MakeRadial(
            (0, 0), r * 2.55,
            [skia.Color(255, 232, 145, int(205 * glow)), skia.Color(255, 220, 120, 0)]
        )
        canvas.drawCircle(0, 0, r * 2.55, skia.Paint(Shader=g_shader, AntiAlias=True))

    body = skia.Path()
    wob = math.sin(t * 9.0 + seed * 1.7) * 5.5 if mood != "sleepy" else math.sin(t * 2.4 + seed) * 2.5
    lag = hair_lag * 14.0
    body.moveTo(-r * 0.92, r * 0.45)
    body.cubicTo(-r * 1.08, -r * 0.35, -r * 0.65, -r * 0.95, -r * 0.25, -r * 0.88 + wob)
    body.lineTo(-r * 0.10 + lag, -r * 1.24 + wob)
    body.lineTo(r * 0.06 + lag * 0.5, -r * 0.92 + wob)
    body.lineTo(r * 0.30 + lag, -r * 1.18 - wob * 0.5)
    body.lineTo(r * 0.36, -r * 0.84)
    body.cubicTo(r * 0.82, -r * 0.82, r * 1.08, -r * 0.25, r * 0.92, r * 0.45)
    body.cubicTo(r * 0.85, r * 0.95, -r * 0.85, r * 0.95, -r * 0.92, r * 0.45)
    body.close()

    if mood == "party":
        arm_ang = math.sin(t * 18.0 + seed * 2.3) * 36
        for side in (-1, 1):
            ap = skia.Path()
            ap.moveTo(side * r * 0.82, 0)
            ap.quadTo(side * r * 1.12, -r * 0.20, side * r * 1.32, -r * 0.52 + side * arm_ang * 0.65)
            canvas.drawPath(ap, stroke_paint(19, INK))
            canvas.drawPath(ap, stroke_paint(11, color))

    if glow < 0.5:
        canvas.save(); canvas.translate(10, 12); canvas.drawPath(body, fill_paint(INK)); canvas.restore()

    fill_c = WARM_GLOW if glow > 0.72 else color
    canvas.drawPath(body, fill_paint(fill_c))
    canvas.drawPath(body, stroke_paint(8, INK))
    canvas.drawOval(skia.Rect.MakeXYWH(-r * 0.58, -r * 0.55, r * 0.26, r * 0.16), fill_paint(skia.Color(255, 255, 255, 185)))

    ey = -r * 0.08
    ex_off = r * 0.32
    if mood == "cheeky":
        blink = ((t + seed * 0.37) % 2.6) > 2.48
        for ex in (-ex_off, ex_off):
            if blink:
                canvas.drawLine(ex - r * 0.16, ey, ex + r * 0.16, ey, stroke_paint(6, INK))
                continue
            canvas.drawCircle(ex, ey, r * 0.24, fill_paint(WHITE))
            canvas.drawCircle(ex, ey, r * 0.24, stroke_paint(5.5, INK))
            px = ex + math.sin(t * 6.0 + seed) * 6
            canvas.drawCircle(px, ey, r * 0.11, fill_paint(INK))
            canvas.drawCircle(px - 3, ey - 3, r * 0.04, fill_paint(WHITE))
        mp = skia.Path()
        mp.moveTo(-r * 0.34, r * 0.28); mp.quadTo(0, r * 0.64, r * 0.34, r * 0.28); mp.close()
        canvas.drawPath(mp, fill_paint(INK))
        canvas.drawRect(skia.Rect.MakeXYWH(-r * 0.14, r * 0.30, r * 0.12, r * 0.12), fill_paint(WHITE))
        canvas.drawRect(skia.Rect.MakeXYWH(r * 0.04, r * 0.30, r * 0.12, r * 0.12), fill_paint(WHITE))
    elif mood == "scared":
        # 抬头看巴掌压顶：瞳孔缩成小针尖剧烈震颤 + O形惊恐嘴
        for ex in (-ex_off, ex_off):
            canvas.drawCircle(ex, ey - 6, r * 0.28, fill_paint(WHITE))
            canvas.drawCircle(ex, ey - 6, r * 0.28, stroke_paint(6, INK))
            canvas.drawCircle(ex + math.sin(t * 60) * 3, ey - 14, r * 0.06, fill_paint(INK))
        canvas.drawOval(skia.Rect.MakeXYWH(-r * 0.22, r * 0.24, r * 0.44, r * 0.36), fill_paint(INK))
    elif mood == "squashed":
        for ex in (-ex_off, ex_off):
            d = r * 0.16
            canvas.drawLine(ex - d, ey - d, ex + d, ey + d, stroke_paint(7, INK))
            canvas.drawLine(ex + d, ey - d, ex - d, ey + d, stroke_paint(7, INK))
        canvas.drawRoundRect(skia.Rect.MakeXYWH(-r * 0.14, r * 0.22, r * 0.28, r * 0.38), 12, 12, fill_paint(BLUSH))
        canvas.drawRoundRect(skia.Rect.MakeXYWH(-r * 0.14, r * 0.22, r * 0.28, r * 0.38), 12, 12, stroke_paint(5, INK))
    elif mood == "party":
        for ex in (-ex_off, ex_off):
            canvas.drawCircle(ex, ey, r * 0.26, fill_paint(WHITE))
            canvas.drawCircle(ex, ey, r * 0.26, stroke_paint(5.5, INK))
            canvas.drawCircle(ex + math.sin(t * 14 + seed) * 4, ey - 2, r * 0.10, fill_paint(INK))
        mouth_h = r * (0.34 + 0.14 * abs(math.sin(t * 14 + seed)))
        canvas.drawOval(skia.Rect.MakeXYWH(-r * 0.24, r * 0.18, r * 0.48, mouth_h), fill_paint(INK))
        canvas.drawOval(skia.Rect.MakeXYWH(-r * 0.14, r * 0.36, r * 0.28, r * 0.18), fill_paint(CORAL))
    elif mood == "sleepy":
        for ex in (-ex_off, ex_off):
            arc = skia.Path()
            arc.moveTo(ex - r * 0.18, ey + 2); arc.quadTo(ex, ey + r * 0.18, ex + r * 0.18, ey + 2)
            canvas.drawPath(arc, stroke_paint(6.5, INK))
            canvas.drawOval(skia.Rect.MakeXYWH(ex - r * 0.16, ey + r * 0.20, r * 0.32, r * 0.16), fill_paint(skia.Color(255, 143, 163, 185)))
        mp = skia.Path()
        mp.moveTo(-r * 0.12, r * 0.34); mp.quadTo(0, r * 0.46, r * 0.12, r * 0.34)
        canvas.drawPath(mp, stroke_paint(5.5, INK))

    canvas.restore()

# ---- 角色 3：波普漫画大手（布尔并集无接缝） ----
def draw_pop_hand(canvas, cx, cy, mode="poke", scale=1.0, rot=0.0):
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(rot)
    canvas.scale(scale, scale)

    skin = C("#FFD6A5")
    cuff = C("#38BDF8")

    if mode == "poke":
        p1 = skia.Path()
        p1.addRoundRect(skia.Rect.MakeXYWH(-45, -180, 56, 175), 28, 28)
        p2 = skia.Path()
        p2.addRoundRect(skia.Rect.MakeXYWH(-75, -35, 165, 145), 42, 42)
        p = skia.Op(p1, p2, skia.kUnion_PathOp)
        canvas.save(); canvas.translate(12, 14); canvas.drawPath(p, fill_paint(INK)); canvas.restore()
        canvas.drawPath(p, fill_paint(skin))
        canvas.drawPath(p, stroke_paint(9, INK))
        for fx in (18, 52):
            canvas.drawLine(fx, -22, fx, 28, stroke_paint(7, INK))
        cuff_r = skia.Rect.MakeXYWH(-72, 95, 158, 120)
        canvas.drawRoundRect(cuff_r, 18, 18, fill_paint(cuff))
        canvas.drawRoundRect(cuff_r, 18, 18, stroke_paint(9, INK))
    else:
        p = skia.Path()
        p.addRoundRect(skia.Rect.MakeXYWH(-100, -55, 195, 150), 46, 46)
        for idx, fx in enumerate((-78, -32, 16, 62)):
            fh = 135 if idx in (1, 2) else 115
            fp = skia.Path()
            fp.addRoundRect(skia.Rect.MakeXYWH(fx - 22, -165 + (135 - fh), 44, fh), 22, 22)
            p = skia.Op(p, fp, skia.kUnion_PathOp)
        canvas.save(); canvas.translate(12, 14); canvas.drawPath(p, fill_paint(INK)); canvas.restore()
        canvas.drawPath(p, fill_paint(skin))
        canvas.drawPath(p, stroke_paint(9, INK))
        cuff_r = skia.Rect.MakeXYWH(-85, 85, 168, 110)
        canvas.drawRoundRect(cuff_r, 18, 18, fill_paint(cuff))
        canvas.drawRoundRect(cuff_r, 18, 18, stroke_paint(9, INK))

    canvas.restore()

def draw_impact_burst(canvas, cx, cy, intensity, label="", color=YELLOW):
    if intensity <= 0.02:
        return
    canvas.save()
    canvas.translate(cx, cy)
    s = 0.45 + intensity * 0.85
    canvas.scale(s, s)
    canvas.rotate(math.sin(intensity * 6.0) * 8.0)
    p = skia.Path()
    spikes = 10
    for i in range(spikes * 2):
        ang = i * math.pi / spikes
        rad = 122 if i % 2 == 0 else 60
        x, y = math.cos(ang) * rad, math.sin(ang) * rad
        if i == 0:
            p.moveTo(x, y)
        else:
            p.lineTo(x, y)
    p.close()
    canvas.drawPath(p, fill_paint(color))
    canvas.drawPath(p, stroke_paint(7, INK))
    if label:
        draw_text_centered(canvas, label, 0, 0, 56, INK)
    canvas.restore()

# ---- Act 5 & 6：奶油格子暖棉被 + 带星尘尾迹小绵羊 ----
def draw_cozy_blanket(canvas, top_y, t, wave_amp=14.0):
    if top_y >= H + 40:
        return
    p = skia.Path()
    p.moveTo(-20, H + 20)
    p.lineTo(-20, top_y + 20)
    for x in range(0, W + 120, 120):
        dy = math.sin(x * 0.008 + t * 2.2) * wave_amp
        p.quadTo(x - 60, top_y - 18 + dy, x, top_y + 12 + dy)
    p.lineTo(W + 20, H + 20)
    p.close()

    canvas.save(); canvas.translate(0, -10); canvas.drawPath(p, fill_paint(skia.Color(20, 18, 29, 90))); canvas.restore()
    canvas.save()
    canvas.clipPath(p)
    canvas.drawPath(p, fill_paint(CREAM_WARM))
    gp = stroke_paint(6, C("#F2CF96"))
    for gx in range(0, W + 80, 96):
        canvas.drawLine(gx, top_y - 40, gx, H, gp)
    for gy in range(int(top_y), H + 80, 96):
        canvas.drawLine(0, gy, W, gy, gp)
    canvas.restore()
    canvas.drawPath(p, stroke_paint(10, INK))

def draw_sheep(canvas, cx, cy, scale=1.0, rot=0.0):
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(rot)
    canvas.scale(scale, scale)
    puffs = [(-38, -10, 32), (0, -28, 36), (38, -10, 32), (24, 22, 30), (-24, 22, 30)]
    for px, py, pr in puffs:
        canvas.drawCircle(px, py, pr, fill_paint(WHITE))
        canvas.drawCircle(px, py, pr, stroke_paint(6, INK))
    canvas.drawCircle(0, 0, 34, fill_paint(WHITE))
    canvas.drawCircle(48, 2, 24, fill_paint(INK))
    canvas.drawOval(skia.Rect.MakeXYWH(28, -18, 16, 10), fill_paint(INK))
    arc = skia.Path()
    arc.moveTo(44, 0); arc.quadTo(52, 8, 60, 0)
    canvas.drawPath(arc, stroke_paint(4, WHITE))
    canvas.restore()

def draw_top_hud(canvas, time_str, status_str, badge_color=CORAL, kick=0.0, rot=0.0):
    cx, cy = 475, 185
    s = 1.0 + kick * 0.055
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(rot)
    canvas.scale(s, s)
    draw_pop_pill(canvas, 0, 0, f"{time_str}  {status_str}", bg_color=badge_color, text_color=INK, font_size=44, pad_x=38, pad_y=20, shadow=10)
    canvas.restore()

# ---- 打破网格：16 只自由弹跳怪兽参数（大小错落、独立相位、活跃位移） ----
def get_party_monsters():
    rng = np.random.default_rng(20261217)
    items = []
    # 有机散落，告别整齐 4x4 表格感
    anchors = [
        (160, 560), (350, 520), (580, 540), (790, 575),
        (195, 775), (430, 745), (675, 760), (835, 815),
        (155, 1020), (365, 1055), (610, 1045), (815, 1075),
        (215, 1295), (445, 1275), (665, 1300), (820, 1335),
    ]
    for i, (ax, ay) in enumerate(anchors):
        r = rng.uniform(58, 86)
        c = MONSTER_COLORS[i % len(MONSTER_COLORS)]
        ph = rng.uniform(0.0, 1.0)
        freq = 1.0 if i % 3 != 0 else 2.0  # 部分怪兽双倍速狂跳，更有灵动层次！
        sway_x = rng.uniform(18, 42) * (1 if i % 2 == 0 else -1)
        items.append((ax, ay, r, c, ph, freq, sway_x))
    return items

PARTY_MONSTERS = get_party_monsters()

# ---- 主帧渲染函数 ----
def render_frame(t: float) -> skia.Image:
    surface = skia.Surface(W, H)
    canvas = surface.getCanvas()

    kick = beat_kick(t, 7.0)
    b = t / BEAT  # 0..48

    calm_mix = clamp((t - 34 * BEAT) / (2.5 * BEAT))
    chaos_level = clamp((t - 24 * BEAT) / (5 * BEAT)) * (1.0 - calm_mix)

    # 镜头微震
    shake_amp = 0.0
    for hit_b in (1.5, 5.5, 12.0, 16.0, 18.0, 20.0):
        shake_amp += pulse_at(t, hit_b * BEAT, 0.30) * 20.0
    if 24 <= b < 34:
        shake_amp += kick * 12.0
    shx = math.sin(t * 82.0) * shake_amp
    shy = math.cos(t * 95.0) * shake_amp

    canvas.save()
    canvas.translate(shx, shy)
    draw_background(canvas, t, calm_mix=calm_mix, chaos_level=chaos_level)

    # ==========================================================
    # ACT 1 (0..8拍 | 0.00..3.75s): 倔强按开关 -> 弹性甩回 + 星芒飞溅
    # ==========================================================
    if b < 8.0:
        knob_pos = 0.0
        mood = "smug"
        squash = 0.0
        sw_rot = math.sin(t * 3.8) * 2.5
        sw_bob = math.sin(t * 4.5) * 10.0
        hand_x, hand_y, hand_rot = 640, 1520, -18
        look_x, look_y = 0.5, 0.8  # 偷瞄下方手指

        if 0.55 <= b < 1.5:
            u = ease_in_out_cubic((b - 0.55) / 0.95)
            knob_pos = lerp(0.0, 0.90, u)
            mood = "strained"
            squash = u * 0.72
            sw_rot = lerp(0.0, 5.5, u)
            hand_x = lerp(640, 490, u)
            hand_y = lerp(1460, 1010, u)
        elif 1.5 <= b < 2.8:
            u = (b - 1.5) / 1.3
            knob_pos = max(0.0, 0.90 * (1.0 - ease_out_elastic(min(1.0, u * 1.45))))
            squash = -pulse_at(t, 1.5 * BEAT, 0.38) * 1.35
            sw_rot = math.sin((b - 1.5) * 18.0) * 11.0 * clamp(1.0 - u)
            hand_x = lerp(490, 770, ease_out_back(min(1.0, u * 1.3)))
            hand_y = lerp(1010, 1480, ease_out_cubic(min(1.0, u * 1.3)))
            hand_rot = lerp(-18, 28, ease_out_cubic(min(1.0, u * 1.3)))
        elif 4.35 <= b < 5.5:
            u = ease_in_out_cubic((b - 4.35) / 1.15)
            knob_pos = lerp(0.0, 0.98, u)
            mood = "strained"
            squash = u * 0.95
            sw_rot = lerp(0.0, 7.5, u)
            hand_x = lerp(700, 520, u)
            hand_y = lerp(1480, 995, u)
        elif 5.5 <= b < 8.0:
            u = (b - 5.5) / 1.5
            knob_pos = max(0.0, 0.98 * (1.0 - ease_out_elastic(min(1.0, u * 1.5))))
            squash = -pulse_at(t, 5.5 * BEAT, 0.45) * 1.6
            sw_rot = math.sin((b - 5.5) * 20.0) * 14.0 * clamp(1.0 - u)
            hand_x = lerp(520, 860, ease_out_back(min(1.0, u * 1.3)))
            hand_y = lerp(995, 1600, ease_out_cubic(min(1.0, u * 1.3)))
            hand_rot = lerp(-18, 42, ease_out_cubic(min(1.0, u * 1.3)))

        # 弹回瞬间漫画放射线
        ray_i = max(pulse_at(t, 1.5 * BEAT, 0.4), pulse_at(t, 5.5 * BEAT, 0.45))
        draw_action_rays(canvas, 480, 860, ray_i, YELLOW)

        draw_sleep_switch(
            canvas, 480, 860 + sw_bob, knob_pos=knob_pos,
            scale=1.08 + kick * 0.035, rot=sw_rot, mood=mood, squash=squash,
            t=t, look_x=look_x, look_y=look_y
        )
        draw_pop_hand(canvas, hand_x, hand_y, mode="poke", scale=1.06, rot=hand_rot)

        draw_spark_burst(canvas, 340, 820, t, 1.5 * BEAT, 0.55, 8, YELLOW)
        draw_spark_burst(canvas, 340, 820, t, 5.5 * BEAT, 0.60, 10, CORAL)

        p1 = pulse_at(t, 1.5 * BEAT, 0.50)
        if p1 > 0:
            draw_impact_burst(canvas, 290, 600, p1, "啪！", YELLOW)
        p2 = pulse_at(t, 5.5 * BEAT, 0.58)
        if p2 > 0:
            draw_impact_burst(canvas, 280, 580, p2, "休想！", CORAL)

        draw_top_hud(canvas, "03:00", "立即入睡", badge_color=CREAM, kick=kick, rot=math.sin(t * 3.5) * 1.5)

    # ==========================================================
    # ACT 2 (8..16拍 | 3.75..7.50s): 蹦跳怪兽 + 黑影压顶惊恐 -> 一掌拍扁！
    # ==========================================================
    elif b < 16.0:
        sw_y = lerp(860, 500, ease_out_back(clamp((b - 8.0) / 1.3)))
        sw_s = lerp(1.08, 0.72, ease_out_cubic(clamp((b - 8.0) / 1.3)))
        draw_sleep_switch(canvas, 480, sw_y, knob_pos=0.0, scale=sw_s, rot=math.sin(t * 5) * 2.5, mood="smug", t=t)

        # 小怪兽蹦跳出场
        pop_u = ease_out_elastic(clamp((b - 8.15) / 1.4))
        bh, bsx, bsy = bounce_physics((b - 8.0) * 0.5)
        m_y = lerp(610, 1045, clamp(pop_u, 0.0, 1.15)) - bh * 52
        m_sx, m_sy = bsx, bsy
        m_mood = "cheeky"
        m_rot = math.sin(t * 8.0) * 6.0

        hand_show = False
        hand_x, hand_y, hand_rot = 480, 320, 0.0
        # 拍扁前蓄力：脚下黑影突然变大，小怪兽抬头惊恐抖动！
        if 10.6 <= b < 12.0:
            hand_show = True
            u = ease_in_out_cubic((b - 10.6) / 1.4)
            tremble = math.sin(t * 65.0) * 10.0 * u
            hand_x = 480 + tremble
            hand_y = lerp(1680, 710, u)
            hand_rot = lerp(14, -14, u)
            # 怪兽脚下压顶黑影
            sh_r = lerp(60, 210, u)
            canvas.drawOval(skia.Rect.MakeXYWH(480 - sh_r, 1130 - sh_r * 0.22, sh_r * 2, sh_r * 0.44), fill_paint(skia.Color(10, 8, 20, int(130 * u))))
            if b > 11.25:
                m_mood = "scared"
                m_sx = 0.92 + math.sin(t * 60) * 0.06
                m_sy = 1.12
                m_rot = math.sin(t * 55) * 8.0
        elif 12.0 <= b < 16.0:
            u = clamp((b - 12.0) / 0.22)
            hand_show = b < 14.0
            if b < 12.22:
                hand_y = lerp(710, 1020, ease_out_cubic(u))
            else:
                ret_u = ease_out_back(clamp((b - 12.22) / 0.72))
                hand_x = lerp(480, 775, ret_u)
                hand_y = lerp(1020, 700, ret_u)
                hand_rot = lerp(0, 28, ret_u)
            sq = ease_out_cubic(clamp((b - 12.0) / 0.20))
            rebound = math.sin((b - 12.2) * 18.0) * 0.12 * clamp(1.0 - (b - 12.2) / 2.5) if b > 12.2 else 0.0
            m_sx = lerp(1.0, 1.92, sq) + rebound
            m_sy = lerp(1.0, 0.42, sq) - rebound * 0.5
            m_y = lerp(1045, 1140, sq)
            m_rot = 0.0
            m_mood = "squashed"

        p_slap = pulse_at(t, 12.0 * BEAT, 0.65)
        draw_action_rays(canvas, 480, 1060, p_slap, CORAL)
        draw_monster(canvas, 480, m_y, r=136, color=CORAL, mood=m_mood, squash_x=m_sx, squash_y=m_sy, rot=m_rot, t=t, seed=1, hair_lag=math.sin(t * 10))
        draw_spark_burst(canvas, 480, 1100, t, 12.0 * BEAT, 0.65, 10, YELLOW)

        if 8.7 <= b < 11.4:
            bs = ease_out_back(clamp((b - 8.7) / 0.75))
            draw_speech_bubble(canvas, 480, 755 + math.sin(t * 6) * 8, "十年前那句蠢话", bg_color=WHITE, font_size=44, scale=bs, rot=-3.0 + math.sin(t * 5) * 2.5)

        if hand_show:
            draw_pop_hand(canvas, hand_x, hand_y, mode="slap", scale=1.18, rot=hand_rot)

        if p_slap > 0:
            draw_impact_burst(canvas, 245, 855, p_slap, "啪叽！", YELLOW)

        draw_top_hud(canvas, "03:02", "大脑强制开机", badge_color=YELLOW, kick=kick, rot=math.sin(t * 6) * 2.0)

    # ==========================================================
    # ACT 3 (16..24拍 | 7.50..11.25s): 史莱姆果冻连环分裂 2 -> 4 -> 8！
    # ==========================================================
    elif b < 24.0:
        draw_sleep_switch(canvas, 480, 415, knob_pos=0.0, scale=0.62, rot=math.sin(t * 16) * 5, mood="panic", t=t)

        if b < 18.0:
            count, stage_b, label_tag = 2, 16.0, "越压越精神 ×2"
        elif b < 20.0:
            count, stage_b, label_tag = 4, 18.0, "越压越精神 ×4"
        else:
            count, stage_b, label_tag = 8, 20.0, "越压越精神 ×8"

        split_u = ease_out_elastic(clamp((b - stage_b) / 0.85))
        positions_map = {
            2: [(295, 1020), (665, 1005)],
            4: [(255, 785), (695, 765), (275, 1185), (670, 1205)],
            8: [
                (195, 700), (475, 665), (755, 715),
                (230, 995), (510, 1020), (765, 975),
                (300, 1295), (665, 1280),
            ],
        }
        pts = positions_map[count]
        for idx, (tx, ty) in enumerate(pts):
            bh, bsx, bsy = bounce_physics((t / BEAT) * 0.5 + idx * 0.17)
            mx = lerp(480, tx, clamp(split_u, 0.0, 1.15)) + math.sin(t * 5.0 + idx * 1.4) * 16
            my = lerp(1020, ty, clamp(split_u, 0.0, 1.15)) - bh * 58
            draw_monster(
                canvas, mx, my, r=108 if count <= 4 else 82,
                color=MONSTER_COLORS[idx % len(MONSTER_COLORS)],
                mood="cheeky" if count < 8 else "party",
                squash_x=bsx, squash_y=bsy,
                rot=math.sin(t * 9.0 + idx * 1.2) * 13, t=t, seed=idx + 10,
                hair_lag=math.cos(t * 9.0 + idx)
            )

        if 16.9 <= b < 19.9:
            draw_speech_bubble(canvas, 480, 565 + math.sin(t * 7) * 8, "明早忘回消息", bg_color=CREAM, font_size=42, scale=ease_out_back(clamp((b - 16.9) / 0.55)), rot=math.sin(t * 6) * 3)
        elif b >= 20.3:
            draw_speech_bubble(canvas, 325, 525 + math.sin(t * 7) * 7, "余额还剩多少", bg_color=WHITE, font_size=38, scale=ease_out_back(clamp((b - 20.3) / 0.55)), rot=-3.5 + math.sin(t * 5) * 2.5)
            draw_speech_bubble(canvas, 645, 1145 + math.cos(t * 7) * 7, "明天一定早睡", bg_color=CREAM, font_size=38, scale=ease_out_back(clamp((b - 21.3) / 0.55)), rot=3.5 - math.sin(t * 5) * 2.5)

        for sb in (16.0, 18.0, 20.0):
            draw_spark_burst(canvas, 480, 960, t, sb * BEAT, 0.5, 8, MINT)
            ps = pulse_at(t, sb * BEAT, 0.48)
            if ps > 0:
                draw_impact_burst(canvas, 740, 495, ps * 1.15, "×2!", MINT)

        draw_top_hud(canvas, "03:04", label_tag, badge_color=CORAL, kick=kick, rot=math.sin(t * 10) * 2.5)

    # ==========================================================
    # ACT 4 (24..34拍 | 11.25..15.94s): 16 只果冻沸腾蹦迪 + 漂浮音符！
    # ==========================================================
    elif b < 34.0:
        draw_action_rays(canvas, 480, 920, 0.25 + kick * 0.45, YELLOW, count=16)

        draw_sleep_switch(
            canvas, 480 + math.sin(t * 28) * 10, 355 + math.cos(t * 24) * 6,
            knob_pos=0.0, scale=0.46, rot=-7 + math.sin(t * 26) * 8, mood="panic", t=t
        )

        for idx, (bx, by, r, col, ph, freq, sway_x) in enumerate(PARTY_MONSTERS):
            bh, bsx, bsy = bounce_physics((t / BEAT) * 0.5 * freq + ph)
            mx = bx + math.sin((t / BEAT) * math.pi * 0.5 + ph * 6.28) * sway_x
            my = by - bh * 72
            rot = math.sin((t / BEAT) * math.pi * freq + ph * 6.28) * 22
            draw_monster(
                canvas, mx, my, r=r, color=col, mood="party",
                squash_x=bsx, squash_y=bsy, rot=rot, t=t, seed=idx + 30,
                hair_lag=math.cos((t / BEAT) * math.pi + ph * 6.28)
            )

        draw_floating_music_notes(canvas, t, 1.0)

        # 中央大号弹跳节奏胶囊（踩拍弹性放大）
        pill_s = 1.0 + kick * 0.14
        canvas.save()
        canvas.translate(480, 930)
        canvas.scale(pill_s, pill_s)
        if int(b) % 2 == 0:
            draw_pop_pill(canvas, 0, 0, "睡 不 着 ！", bg_color=YELLOW, text_color=INK, font_size=70, pad_x=48, pad_y=26, shadow=14, rot=-6 + kick * 7)
        else:
            draw_pop_pill(canvas, 0, 0, "再刷五分钟！", bg_color=CORAL, text_color=WHITE, font_size=64, pad_x=44, pad_y=24, shadow=14, rot=5 - kick * 7)
        canvas.restore()

        draw_top_hud(canvas, "03:06", "脑内凌晨蹦迪", badge_color=CORAL, kick=kick, rot=math.sin(t * 14) * 3.5)

    # ==========================================================
    # ACT 5 (34..36拍 | 15.94..16.875s): 0.45s 骤停抽空 · 抖开拉起暖棉被
    # ==========================================================
    elif b < 36.0:
        u = ease_out_back(clamp((b - 34.0) / 1.85), s=1.15)
        for idx, (bx, by, r, col, ph, freq, sway_x) in enumerate(PARTY_MONSTERS):
            draw_monster(canvas, bx, by, r=r, color=col, mood="cheeky", t=34 * BEAT, seed=idx + 30)

        blanket_y = lerp(H + 60, 880, u)
        draw_cozy_blanket(canvas, blanket_y, t, wave_amp=26.0 * (1.0 - clamp((b - 34.0) / 2.0)) + 14.0)
        draw_top_hud(canvas, "03:07", "算了…", badge_color=CREAM, kick=0.0)

    # ==========================================================
    # ACT 6 (36..48拍 | 16.875..22.50s): 怪兽波浪探头变暖夜灯 + 星尘绵羊
    # ==========================================================
    else:
        u_all = ease_out_cubic(clamp((b - 36.0) / 2.2))
        blanket_y = 920

        # 后排 + 前排小怪兽像地鼠一样依次“啵啵”探出被子边缘，然后点亮暖黄夜灯！
        row_spots = [
            (250, 725, 64, 0.30), (410, 705, 68, 0.50), (575, 710, 68, 0.70), (735, 730, 64, 0.90),
            (170, 880, 74, 0.00), (325, 860, 78, 0.20), (485, 850, 84, 0.40), (645, 865, 78, 0.60), (800, 885, 74, 0.80),
        ]
        for idx, (rx, ry, rr, delay_b) in enumerate(row_spots):
            pop = ease_out_back(clamp((b - 36.0 - delay_b) / 1.05), s=1.8)
            cur_y = lerp(blanket_y + 120, ry, pop)
            breath = math.sin(t * 2.6 + idx * 0.75) * 7.5
            sway_rot = math.sin(t * 1.9 + idx * 0.9) * 5.5
            glow_i = clamp((b - 36.8 - delay_b) / 1.4)
            draw_monster(
                canvas, rx, cur_y + breath, r=rr,
                color=MONSTER_COLORS[idx % len(MONSTER_COLORS)],
                mood="sleepy" if glow_i > 0.25 else "cheeky",
                squash_x=1.0 + math.sin(t * 2.6 + idx) * 0.04,
                squash_y=1.0 - math.sin(t * 2.6 + idx) * 0.04,
                rot=sway_rot, t=t, seed=idx + 50, glow=glow_i
            )

        draw_cozy_blanket(canvas, blanket_y, t, wave_amp=12.0)

        # 跳过天空的小绵羊 + 发光星尘尾迹
        sheep_u = clamp((b - 37.2) / 8.8)
        if 0 < sheep_u < 1:
            for ti in range(1, 6):
                tu = max(0.0, sheep_u - ti * 0.035)
                tx = lerp(120, 880, tu)
                ty = 515 - math.sin(tu * math.pi) * 150
                draw_four_star(canvas, tx, ty, 13 - ti * 1.8, C("#FFE58F", int(210 - ti * 36)), rot=t * 40 + ti * 20)
            sh_x = lerp(120, 880, sheep_u)
            sh_y = 515 - math.sin(sheep_u * math.pi) * 150
            draw_sheep(canvas, sh_x, sh_y, scale=1.08, rot=(0.5 - sheep_u) * 32)

        # 错落飘浮 Zzz...
        for zi, (zx, zy, zs, zph) in enumerate([(190, 595, 48, 0.0), (775, 560, 52, 1.4), (305, 455, 38, 2.7)]):
            drift = (t * 26 + zi * 40) % 85
            alpha = int(clamp(1.0 - drift / 85.0) * 230 * u_all)
            draw_text_centered(canvas, "Zzz", zx + math.sin(t * 2.2 + zph) * 12, zy - drift, zs, skia.Color(255, 229, 143, alpha), tf=TF_LATIN)

        if b >= 37.8:
            cap_u = ease_out_back(clamp((b - 37.8) / 1.3))
            float_y = math.sin(t * 2.4) * 6.0
            canvas.save()
            canvas.translate(480, 1210 + float_y)
            canvas.scale(cap_u, cap_u)
            draw_pop_pill(canvas, 0, 0, "不赶它们走，反而睡着了", bg_color=CREAM, text_color=INK, font_size=50, pad_x=44, pad_y=26, shadow=12)
            canvas.restore()

        draw_top_hud(canvas, "03:07", "已安心入睡", badge_color=WARM_GLOW, kick=0.0)

    canvas.restore()
    return surface.makeImageSnapshot()


def build_preview_sheet(out_name="final_6frames.jpg"):
    key_beats = [
        (1.6, "Act1_弹回星芒"),
        (11.6, "Act2_压顶惊恐"),
        (12.5, "Act2_拍扁薄饼"),
        (20.8, "Act3_分裂x8"),
        (28.3, "Act4_16只沸腾蹦迪"),
        (41.5, "Act6_暖夜灯和解"),
    ]
    thumbs = []
    tw, th = 360, 640
    for kb, tag in key_beats:
        t = kb * BEAT
        img = render_frame(t)
        bgr = img.toarray()[:, :, :3].copy()
        resized = cv2.resize(bgr, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(resized, (0, th - 36), (tw, th), (20, 18, 29), -1)
        cv2.putText(resized, f"b={kb:.1f} ({t:.2f}s)", (12, th - 11), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 244, 210), 2, cv2.LINE_AA)
        thumbs.append(resized)
    sheet = np.vstack([np.hstack(thumbs[:3]), np.hstack(thumbs[3:])])
    out_path = ROOT / "check" / out_name
    cv2.imwrite(str(out_path), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    print("WROTE:", out_path)


def render_full(audio_path: Path):
    out_master = ROOT / "out" / "b002_3am_switch_1080p.mp4"
    out_preview = ROOT / "out" / "b002_3am_switch_preview.mp4"

    cmd = [
        FFMPEG, "-y", "-v", "warning",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(audio_path),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart",
        str(out_master),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(TOTAL_FRAMES):
        t = f / FPS
        img = render_frame(t)
        bgr = np.ascontiguousarray(img.toarray()[:, :, :3])
        proc.stdin.write(bgr.tobytes())
        if (f + 1) % 100 == 0 or f == TOTAL_FRAMES - 1:
            print(f"Rendered {f + 1}/{TOTAL_FRAMES} frames...", flush=True)
    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        sys.exit(f"FFmpeg failed with {ret}")

    subprocess.run([
        FFMPEG, "-y", "-v", "warning", "-i", str(out_master),
        "-vf", "scale=720:1280", "-c:v", "libx264", "-preset", "fast", "-crf", "26",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(out_preview),
    ], check=True)
    print("MASTER:", out_master, f"({out_master.stat().st_size / 1e6:.2f} MB)")
    print("PREVIEW:", out_preview, f"({out_preview.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview-sheet", action="store_true")
    ap.add_argument("--render-full", action="store_true")
    ap.add_argument("--audio", type=Path, default=ROOT / "audio" / "b002_mix_v2.wav")
    args = ap.parse_args()
    if args.preview_sheet:
        build_preview_sheet()
    if args.render_full:
        render_full(args.audio)
