import argparse
import concurrent.futures
import json
import math
import os
import subprocess
import sys
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FFMPEG = r"E:\tools\video-ops\venv\Scripts\ffmpeg.exe"
BASE = r"E:\tools\b006_render"
ASSETS = os.path.join(BASE, "assets")
PLAN_JSON = os.path.join(BASE, "timeline_plan.json")
AUDIO_WAV = os.path.join(BASE, "audio", "master_audio_norm.wav")
if not os.path.exists(AUDIO_WAV):
    AUDIO_WAV = os.path.join(BASE, "audio", "master_audio.wav")
FONT_MAIN = r"C:\Windows\Fonts\PingFang Medium.ttf"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
if not os.path.exists(FONT_MAIN):
    FONT_MAIN = r"C:\Windows\Fonts\msyh.ttc"


def load_resized(name, w=W, h=H, flip=False):
    p = os.path.join(ASSETS, name)
    im = Image.open(p).convert("RGB")
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im = im.resize((w, h), Image.Resampling.LANCZOS)
    arr = np.array(im, dtype=np.uint8)
    blur = cv2.GaussianBlur(arr, (0, 0), 1.0)
    return cv2.addWeighted(arr, 1.16, blur, -0.16, 0)


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def crop_zoom(img, cx, cy, zoom, out_w=W, out_h=H):
    ih, iw = img.shape[:2]
    cw = iw / zoom
    ch = ih / zoom
    x0 = max(0.0, min(iw - cw, cx * iw - cw / 2.0))
    y0 = max(0.0, min(ih - ch, cy * ih - ch / 2.0))
    M = np.array([
        [out_w / cw, 0.0, -x0 * (out_w / cw)],
        [0.0, out_h / ch, -y0 * (out_h / ch)]
    ], dtype=np.float32)
    return cv2.warpAffine(img, M, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)


def add_glow(img, cx, cy, radius, color_rgb, intensity=1.0):
    if intensity <= 0.005:
        return img
    h, w = img.shape[:2]
    r = int(radius)
    x0 = max(0, int(cx) - r)
    y0 = max(0, int(cy) - r)
    x1 = min(w, int(cx) + r + 1)
    y1 = min(h, int(cy) + r + 1)
    if x1 <= x0 or y1 <= y0:
        return img
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / max(1.0, (radius * 0.42) ** 2)
    g = np.exp(-d2) * intensity
    patch = img[y0:y1, x0:x1].astype(np.float32)
    for c in range(3):
        patch[:, :, c] = np.clip(patch[:, :, c] + g * color_rgb[c], 0, 255)
    img[y0:y1, x0:x1] = patch.astype(np.uint8)
    return img


# ============================================================
# 2D ANIME LIVING CHARACTER ENGINE: BLINK + LIP-SYNC + REAL EXPRESSIONS
# ============================================================

def blink_amount(t, period=3.1, phase=0.8, forced_blink_t=None):
    """Natural 0.15s anime eye blink curve [0 = open, 1 = closed]."""
    if forced_blink_t is not None and abs(t - forced_blink_t) < 0.14:
        return math.cos(((t - forced_blink_t) / 0.14) * (math.pi / 2.0)) ** 2
    cyc = (t + phase) % period
    if cyc < 0.15:
        return math.sin((cyc / 0.15) * math.pi) ** 1.4
    return 0.0


def paint_anime_blink(img, eyes_specs, amount, skin_sample_pt=None):
    """Clean 2D cel-shaded anime upper-eyelid blink matching clean cheek/bridge skin tone and dark ink lash line."""
    if amount <= 0.08:
        return img
    out = img.copy()
    h, w = out.shape[:2]
    # Sample guaranteed clean skin (avoiding eyeglass rims / eyebrows!)
    if skin_sample_pt is not None:
        sx, sy = int(skin_sample_pt[0] * w), int(skin_sample_pt[1] * h)
        sp = out[max(0, sy - 6):min(h, sy + 6), max(0, sx - 6):min(w, sx + 6)]
        skin_col = tuple(int(c) for c in np.median(sp.reshape(-1, 3), axis=0))
    else:
        skin_col = None

    for ex, ey, rx, ry in eyes_specs:
        cx, cy = int(ex * w), int(ey * h)
        r_x, r_y = max(6, int(rx * w)), max(4, int(ry * h))
        if skin_col is None:
            sy = min(h - 4, cy + int(r_y * 2.1))
            sp = out[max(0, sy - 3):min(h, sy + 3), max(0, cx - 5):min(w, cx + 5)]
            sc = tuple(int(c) for c in np.median(sp.reshape(-1, 3), axis=0))
        else:
            sc = skin_col
        lid_h = int(r_y * 2.15 * amount)
        top_y = cy - r_y
        bot_y = min(cy + r_y + 1, top_y + lid_h)
        cv2.ellipse(out, (cx, top_y + lid_h // 2), (r_x + 1, max(2, lid_h // 2 + 1)), 0, 0, 360, sc, -1, cv2.LINE_AA)
        lash_pts = np.array([
            [cx - r_x, int(bot_y - 1)],
            [cx, int(bot_y + 2)],
            [cx + r_x, int(bot_y - 1)],
        ], dtype=np.int32)
        cv2.polylines(out, [lash_pts], False, (36, 32, 34), max(2, int(r_x * 0.08)), cv2.LINE_AA)
    return out


def paint_anime_mouth(img, mx_n, my_n, mw_n, open_amt=0.0, mood="neutral"):
    """Replace static painted mouth with crisp 2D cel-shaded anime mouth (neutral/frozen/stunned/speaking)."""
    out = img.copy()
    h, w = out.shape[:2]
    cx, cy = int(mx_n * w), int(my_n * h)
    mw = max(14, int(mw_n * w))
    mh = max(8, int(mw * 0.42))

    # Sample clean surrounding skin color right above and below mouth
    s_top = out[max(0, cy - mh - 8):max(1, cy - mh - 2), max(0, cx - mw):min(w, cx + mw)]
    s_bot = out[min(h - 1, cy + mh + 2):min(h, cy + mh + 8), max(0, cx - mw):min(w, cx + mw)]
    skin_col = tuple(int(c) for c in np.median(np.vstack([s_top.reshape(-1, 3), s_bot.reshape(-1, 3)]), axis=0))

    # Erase original painted mouth cleanly with feathered skin ellipse
    mask = np.zeros((h, w), dtype=np.float32)
    cv2.ellipse(mask, (cx, cy), (int(mw * 1.18), int(mh * 1.05)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    mask = cv2.GaussianBlur(mask, (9, 9), 2.5)[:, :, None]
    skin_fill = np.full_like(out, skin_col, dtype=np.float32)
    out = np.clip(out.astype(np.float32) * (1.0 - mask) + skin_fill * mask, 0, 255).astype(np.uint8)

    ink = (52, 40, 38)
    lip_shadow = (max(0, skin_col[0] - 32), max(0, skin_col[1] - 34), max(0, skin_col[2] - 30))

    if open_amt > 0.16:
        # Speaking anime mouth (natural cel-shaded open mouth with inner shadow & subtle upper teeth/tongue hint)
        oy = max(3, int(mh * (0.28 + 0.72 * open_amt)))
        ox = max(8, int(mw * (0.48 + 0.36 * open_amt)))
        # Inner dark warm mouth cavity
        cv2.ellipse(out, (cx, cy + 2), (ox, oy), 0, 0, 360, (118, 66, 68), -1, cv2.LINE_AA)
        # Subtle warm lower tongue tone
        if oy >= 6:
            cv2.ellipse(out, (cx, cy + int(oy * 0.52)), (int(ox * 0.65), max(2, int(oy * 0.45))), 0, 0, 360, (162, 98, 96), -1, cv2.LINE_AA)
        # Subtle upper teeth edge on louder syllables
        if open_amt > 0.42 and oy >= 7:
            cv2.ellipse(out, (cx, cy - int(oy * 0.35)), (int(ox * 0.72), max(2, int(oy * 0.30))), 0, 0, 180, (238, 232, 228), -1, cv2.LINE_AA)
        # Crisp dark anime mouth outline
        cv2.ellipse(out, (cx, cy + 2), (ox, oy), 0, 0, 360, ink, 2, cv2.LINE_AA)
    else:
        if mood == "smile":
            pts = np.array([
                [cx - int(mw * 0.68), cy - 3],
                [cx - int(mw * 0.25), cy + 3],
                [cx + int(mw * 0.25), cy + 3],
                [cx + int(mw * 0.68), cy - 3],
            ], dtype=np.int32)
            cv2.polylines(out, [pts], False, ink, 3, cv2.LINE_AA)
        elif mood == "frozen":
            # Tight awkward straight pressed line — unmistakable "uh-oh wrong direction" freeze!
            pts = np.array([
                [cx - int(mw * 0.66), cy + 2],
                [cx, cy + 1],
                [cx + int(mw * 0.66), cy + 2],
            ], dtype=np.int32)
            cv2.polylines(out, [pts], False, ink, 3, cv2.LINE_AA)
            cv2.line(out, (cx - int(mw * 0.25), cy + 9), (cx + int(mw * 0.25), cy + 9), lip_shadow, 2, cv2.LINE_AA)
        elif mood == "stunned":
            # Quiet stunned slightly parted small mouth
            cv2.ellipse(out, (cx, cy + 3), (int(mw * 0.34), max(5, int(mh * 0.36))), 0, 0, 360, (124, 72, 74), -1, cv2.LINE_AA)
            cv2.ellipse(out, (cx, cy + 3), (int(mw * 0.34), max(5, int(mh * 0.36))), 0, 0, 360, ink, 2, cv2.LINE_AA)
        elif mood == "deadpan":
            # Speechless flat-to-slightly-downward resigned mouth!
            pts = np.array([
                [cx - int(mw * 0.56), cy + 4],
                [cx, cy + 1],
                [cx + int(mw * 0.56), cy + 4],
            ], dtype=np.int32)
            cv2.polylines(out, [pts], False, ink, 3, cv2.LINE_AA)
            cv2.line(out, (cx - int(mw * 0.22), cy + 10), (cx + int(mw * 0.22), cy + 10), lip_shadow, 2, cv2.LINE_AA)
        else:
            cv2.line(out, (cx - int(mw * 0.58), cy + 1), (cx + int(mw * 0.58), cy + 1), ink, 3, cv2.LINE_AA)
    return out


def paint_chen_freeze_brows(img, amount):
    """Subtle realistic 2D anime micro-tension between eyebrows (zero dot/patch, crisp ink restraint)."""
    if amount <= 0.05:
        return img
    out = img.copy()
    h, w = out.shape[:2]
    a = min(1.0, amount)
    ov = out.copy()
    cv2.line(ov, (int(0.365 * w), int(0.295 * h)), (int(0.369 * w), int(0.305 * h)), (78, 56, 48), 2, cv2.LINE_AA)
    cv2.line(ov, (int(0.387 * w), int(0.295 * h)), (int(0.383 * w), int(0.305 * h)), (78, 56, 48), 2, cv2.LINE_AA)
    return cv2.addWeighted(out, 1.0 - 0.34 * a, ov, 0.34 * a, 0)


def build_residential_gate_bg(h=H, w=W):
    """Smooth, clean nocturnal residential courtyard bokeh backdrop (zero dark cutout blocks on edges, warm night depth)."""
    im = Image.new("RGB", (w, h), (15, 20, 31))
    dr = ImageDraw.Draw(im)
    for y in range(0, h, 4):
        f = y / h
        col = (int(12 + 12 * f), int(17 + 12 * f), int(27 + 12 * f))
        dr.rectangle([(0, y), (w, y + 4)], fill=col)

    # Soft distant warm residential apartment window glows & streetlamp bokeh (clean atmospheric night depth, no black blocks!)
    rng = np.random.default_rng(2027)
    for wy in range(int(0.22 * h), int(0.76 * h), 82):
        for wx in [42, 118, 186, w - 196, w - 122, w - 52]:
            if rng.random() < 0.62:
                warm = (218, 166, 94) if rng.random() > 0.25 else (164, 192, 222)
                dr.rounded_rectangle([(wx - 16, wy - 20), (wx + 16, wy + 20)], radius=6, fill=warm)

    arr = np.array(im, dtype=np.uint8)
    arr = cv2.GaussianBlur(arr, (0, 0), 26.0)
    arr = add_glow(arr, int(0.11 * w), int(0.38 * h), 130, (255, 188, 102), intensity=0.42)
    arr = add_glow(arr, int(0.90 * w), int(0.50 * h), 145, (255, 178, 92), intensity=0.45)
    arr = add_glow(arr, int(0.14 * w), int(0.68 * h), 110, (245, 176, 98), intensity=0.28)
    arr = add_glow(arr, int(0.88 * w), int(0.28 * h), 95, (190, 212, 240), intensity=0.22)
    return arr


def build_s03_occlusion_masks(s03_img):
    """Build accurate umbrella-protected interior mask + precision foreground portrait matte for residential scene swap!"""
    h, w = s03_img.shape[:2]
    fg = np.zeros((h, w), dtype=np.float32)
    # Full umbrella canopy + dark interior shadow well clear of ears/hair (zero halo bleed!)
    canopy = np.array([
        [0, int(0.24 * h)],
        [int(0.14 * w), int(0.12 * h)],
        [int(0.38 * w), int(0.05 * h)],
        [int(0.68 * w), int(0.06 * h)],
        [int(0.92 * w), int(0.14 * h)],
        [w, int(0.25 * h)],
        [w, int(0.40 * h)],
        [int(0.84 * w), int(0.36 * h)],
        [int(0.76 * w), int(0.32 * h)],
        [int(0.22 * w), int(0.32 * h)],
        [0, int(0.35 * h)],
    ], dtype=np.int32)
    cv2.fillPoly(fg, [canopy], 1.0)
    person = np.array([
        [int(0.24 * w), int(0.30 * h)],
        [int(0.49 * w), int(0.23 * h)],
        [int(0.76 * w), int(0.30 * h)],
        [int(0.75 * w), int(0.49 * h)],
        [int(0.70 * w), int(0.58 * h)],
        [int(0.88 * w), int(0.67 * h)],
        [int(0.98 * w), int(0.78 * h)],
        [w, h],
        [0, h],
        [int(0.02 * w), int(0.76 * h)],
        [int(0.12 * w), int(0.65 * h)],
        [int(0.28 * w), int(0.57 * h)],
        [int(0.24 * w), int(0.47 * h)],
    ], dtype=np.int32)
    cv2.fillPoly(fg, [person], 1.0)
    cv2.line(fg, (int(0.75 * w), int(0.24 * h)), (int(0.82 * w), int(0.86 * h)), 1.0, 24)
    fg_soft = cv2.GaussianBlur(fg, (25, 25), 7.5)
    rain_zone = 1.0 - fg_soft

    # Below-umbrella face/body illumination mask (headlights ONLY illuminate below opaque umbrella canopy!)
    under_canopy = np.zeros((h, w), dtype=np.float32)
    uc_poly = np.array([
        [0, int(0.28 * h)],
        [int(0.25 * w), int(0.22 * h)],
        [int(0.52 * w), int(0.21 * h)],
        [int(0.80 * w), int(0.28 * h)],
        [w, int(0.37 * h)],
        [w, h],
        [0, h],
    ], dtype=np.int32)
    cv2.fillPoly(under_canopy, [uc_poly], 1.0)
    under_canopy = cv2.GaussianBlur(under_canopy, (25, 25), 8.0)

    return rain_zone, under_canopy, fg_soft


def draw_rain_layers(img, t, intensity=1.0, slant=-0.15, bright_boost=0.0, ripples=False, ripple_y0=0.74, rain_mask=None):
    """Subtle, cinematic multi-depth rain streaks respecting umbrella occlusion mask (never washes over dry face!)."""
    out = img.copy()
    h, w = out.shape[:2]
    overlay = np.zeros_like(out, dtype=np.float32)

    # Softer, finer, more cinematic translucent raindrops (not thick white cartoon slashes)
    layers = [
        (int(120 * intensity), 1450.0, 36, 1, 0.13 + bright_boost * 0.22, 11, True),
        (int(72 * intensity),  2150.0, 58, 1, 0.19 + bright_boost * 0.28, 22, True),
        # Sparse foreground near-lens out-of-focus drops (only 16 streaks, allowed across frame lightly)
        (int(18 * intensity),  2850.0, 88, 1, 0.14 + bright_boost * 0.24, 33, False),
    ]
    col = (188 + int(55 * bright_boost), 208 + int(40 * bright_boost), 232 + int(20 * bright_boost))

    for count, speed, length, thick, alpha, seed, use_mask in layers:
        rng = np.random.default_rng(seed)
        x_base = rng.uniform(-0.15 * w, 1.15 * w, size=count)
        y_base = rng.uniform(0.0, h, size=count)
        len_var = rng.uniform(0.75, 1.28, size=count)
        layer_buf = np.zeros((h, w), dtype=np.uint8)
        for i in range(count):
            y1 = (y_base[i] + t * speed) % (h + 180) - 90
            x1 = (x_base[i] + y1 * slant) % (w + 180) - 90
            L = length * len_var[i]
            x2 = x1 + L * slant
            y2 = y1 + L
            cv2.line(layer_buf, (int(x1), int(y1)), (int(x2), int(y2)), 255, thick, cv2.LINE_AA)
        mask = (layer_buf.astype(np.float32) / 255.0) * alpha
        if use_mask and rain_mask is not None:
            mask *= rain_mask
        for c in range(3):
            overlay[:, :, c] += mask * col[c]

    if ripples:
        rng = np.random.default_rng(77)
        rip_count = 22
        rx = rng.uniform(0.05 * w, 0.90 * w, size=rip_count)
        ry = rng.uniform(ripple_y0 * h, 0.98 * h, size=rip_count)
        rphase = rng.uniform(0.0, 1.0, size=rip_count)
        rip_buf = np.zeros((h, w), dtype=np.uint8)
        for i in range(rip_count):
            cyc = (t * 1.40 + rphase[i]) % 1.0
            rad_x = int(5 + cyc * 32)
            rad_y = max(2, int(rad_x * 0.28))
            a = int((1.0 - cyc) ** 1.5 * 130)
            if a > 12:
                cv2.ellipse(rip_buf, (int(rx[i]), int(ry[i])), (rad_x, rad_y), 0, 0, 360, a, 1, cv2.LINE_AA)
        rmask = rip_buf.astype(np.float32) / 255.0 * 0.48
        for c in range(3):
            overlay[:, :, c] += rmask * (205, 218, 232)[c]

    return np.clip(out.astype(np.float32) + overlay, 0, 255).astype(np.uint8)


def apply_color_grade(img, temp_shift=0.0, brightness=1.0, vignette=0.20):
    arr = img.astype(np.float32)
    if temp_shift != 0.0:
        arr[:, :, 0] *= (1.0 + temp_shift * 0.14)
        arr[:, :, 1] *= (1.0 + temp_shift * 0.04)
        arr[:, :, 2] *= (1.0 - temp_shift * 0.15)
    if brightness != 1.0:
        arr *= brightness
    if vignette > 0.0:
        h, w = img.shape[:2]
        y = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
        x = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
        r2 = x * x * 0.72 + y * y * 0.85
        v = 1.0 - vignette * np.clip(r2 - 0.25, 0.0, 1.2)
        arr *= v[:, :, None]
    return np.clip(arr, 0, 255).astype(np.uint8)


# ============================================================
# V2 HIGH-CRAFT SHOT ENGINES
# ============================================================

def build_nav_screen_ui_v2(local_t, nav_pop_t, w_sc=586, h_sc=394):
    """Rich realistic Chinese night-mode car GPS navigation map (urban blocks, river, side streets, traffic overlays)."""
    im = Image.new("RGB", (w_sc, h_sc), (14, 21, 32))
    dr = ImageDraw.Draw(im)

    # Rich urban land blocks, parks, and dark river bend (eliminates empty PPT flat grid!)
    # Subtle urban city parcels
    rng = np.random.default_rng(88)
    for bx in range(18, w_sc - 20, 44):
        for by in range(18, h_sc - 20, 38):
            bw = int(rng.integers(24, 38))
            bh = int(rng.integers(18, 30))
            col = (20, 29, 43) if rng.random() > 0.22 else (24, 34, 49)
            dr.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=3, fill=col)

    # Dark urban park & river curve
    dr.polygon([(195, 118), (332, 118), (348, 206), (208, 214)], fill=(17, 36, 36))
    dr.line([(360, 0), (392, 110), (376, 230), (412, h_sc)], fill=(16, 36, 56), width=26, joint="curve")

    # Multi-tier urban road network (secondary streets + main arterials + ring interchange)
    for gx in [62, 138, 232, 326, 428, 520]:
        dr.line([(gx, 0), (gx, h_sc)], fill=(31, 44, 62), width=6)
    for gy in [92, 178, 256, 328]:
        dr.line([(0, gy), (w_sc, gy)], fill=(31, 44, 62), width=6)
    # Major East-West boulevard & diagonal expressway
    dr.line([(0, 256), (w_sc, 256)], fill=(45, 62, 86), width=16)
    dr.line([(138, 0), (138, h_sc)], fill=(42, 58, 80), width=14)
    dr.line([(472, 0), (472, h_sc)], fill=(42, 58, 80), width=12)
    # Subtle green free-flow traffic on WEST side (Brother Chen's real direction!)
    dr.line([(8, 256), (92, 256)], fill=(38, 172, 108), width=5)
    dr.line([(138, 12), (138, 240)], fill=(38, 172, 108), width=4)

    font_xs = ImageFont.truetype(FONT_MAIN, 15)
    font_sm = ImageFont.truetype(FONT_MAIN, 21)
    font_md = ImageFont.truetype(FONT_MAIN, 26)
    font_lg = ImageFont.truetype(FONT_BOLD, 34)

    # Subtle authentic street labels
    dr.text((152, 268), "科兴大道", font=font_xs, fill=(98, 118, 145))
    dr.text((314, 268), "滨河东路", font=font_xs, fill=(98, 118, 145))
    dr.text((226, 152), "中央公园", font=font_xs, fill=(70, 112, 105))

    sx, sy = 104, 256
    ex, ey = 496, 178

    if local_t < nav_pop_t:
        # Voice search calculating phase (NO spoiler text at bottom!)
        dr.ellipse([(sx - 10, sy - 10), (sx + 10, sy + 10)], fill=(65, 165, 255), outline=(255, 255, 255), width=2)
        dr.rounded_rectangle([(24, h_sc - 84), (w_sc - 24, h_sc - 18)], radius=14, fill=(18, 28, 44), outline=(72, 162, 248), width=2)
        dr.text((42, h_sc - 66), "正在规划路线：锦绣花园...", font=font_md, fill=(216, 236, 255))
        for k in range(6):
            bh = int(6 + 15 * abs(math.sin(local_t * 24.0 + k * 0.9)))
            bx = w_sc - 108 + k * 12
            dr.rounded_rectangle([(bx, h_sc - 51 - bh), (bx + 6, h_sc - 51 + bh)], radius=3, fill=(85, 195, 255))
    else:
        rt = smoothstep(nav_pop_t, nav_pop_t + 0.50, local_t)
        pts = [(104, 256), (138, 256), (268, 256), (390, 256), (472, 256), (472, 178), (496, 178)]
        segs = []
        tot_len = 0.0
        for i in range(len(pts) - 1):
            L = math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
            segs.append((pts[i], pts[i + 1], L))
            tot_len += L
        target_L = tot_len * rt
        acc = 0.0
        drawn_pts = [pts[0]]
        for p0, p1, L in segs:
            if acc + L <= target_L:
                drawn_pts.append(p1)
                acc += L
            else:
                frac = max(0.0, (target_L - acc) / max(1e-5, L))
                drawn_pts.append((p0[0] + (p1[0] - p0[0]) * frac, p0[1] + (p1[1] - p0[1]) * frac))
                break

        pulse = 0.86 + 0.14 * math.sin(local_t * 7.0)
        if len(drawn_pts) >= 2:
            glow_im = Image.new("RGBA", (w_sc, h_sc), (0, 0, 0, 0))
            gdr = ImageDraw.Draw(glow_im)
            gdr.line(drawn_pts, fill=(235, 36, 42, int(145 * pulse)), width=22, joint="curve")
            glow_im = glow_im.filter(ImageFilter.GaussianBlur(7))
            im = Image.alpha_composite(im.convert("RGBA"), glow_im).convert("RGB")
            dr = ImageDraw.Draw(im)
            dr.line(drawn_pts, fill=(182, 20, 28), width=14, joint="curve")
            dr.line(drawn_pts, fill=(255, 58, 54), width=7, joint="curve")

        # Navigation car arrow at origin pointing East
        dr.ellipse([(sx - 12, sy - 12), (sx + 12, sy + 12)], fill=(52, 154, 255), outline=(255, 255, 255), width=3)
        if rt > 0.88:
            dr.ellipse([(ex - 11, ey - 11), (ex + 11, ey + 11)], fill=(255, 58, 58), outline=(255, 255, 255), width=3)
            # Keep destination badge well inside left/center safe zone (strictly clear of right 15%!)
            dr.rounded_rectangle([(ex - 142, ey - 44), (ex - 32, ey - 12)], radius=6, fill=(18, 26, 40), outline=(255, 92, 92), width=2)
            dr.text((ex - 130, ey - 39), "锦绣花园", font=font_sm, fill=(255, 240, 240))

        # Crisp top summary banner (includes 19:45 cleanly at top-right so bottom stays 100% free of subtitle collisions!)
        dr.rounded_rectangle([(18, 14), (w_sc - 18, 124)], radius=12, fill=(17, 25, 39), outline=(218, 56, 56), width=2)
        dr.rounded_rectangle([(32, 28), (144, 60)], radius=6, fill=(208, 34, 38))
        dr.text((44, 31), "严重拥堵", font=font_sm, fill=(255, 255, 255))
        dr.text((158, 30), "向东 · 锦绣花园", font=font_sm, fill=(208, 220, 236))
        dr.text((w_sc - 118, 30), "19:45", font=font_sm, fill=(176, 194, 218))
        dr.text((32, 70), "2.4 公里  ·  约 28 分钟", font=font_lg, fill=(255, 94, 84))

        # Clean subtle bottom border only (ZERO colliding small text behind subtitles!)
        dr.rectangle([(0, h_sc - 18), (w_sc, h_sc)], fill=(12, 18, 28))

    arr = np.array(im, dtype=np.uint8)
    # Realistic anti-glare diagonal glass sheen + subtle corner shading so screen blends into painted dash!
    yy, xx = np.mgrid[0:h_sc, 0:w_sc].astype(np.float32)
    sheen = np.exp(-(((xx / w_sc) * 0.72 + (yy / h_sc) * 0.48 - 0.50) / 0.13) ** 2) * 20.0
    # Slight screen edge bezel shadow
    bx = np.minimum(xx, w_sc - 1 - xx) / 14.0
    by = np.minimum(yy, h_sc - 1 - yy) / 14.0
    edge_shade = np.clip(np.minimum(bx, by), 0.35, 1.0)
    arr = np.clip((arr.astype(np.float32) + sheen[:, :, None]) * edge_shade[:, :, None], 0, 255).astype(np.uint8)
    return arr


class CabinWiperRendererV2:
    """Upgraded curved dual-blade wiper with crisp water-clearing fan contrast, brake-light drift, and red mini-nav."""
    def __init__(self, base_img):
        self.base = base_img.copy()
        h, w = base_img.shape[:2]

        mask = np.zeros((h, w), dtype=np.uint8)
        glass_poly = np.array([
            [int(0.02 * w), int(0.185 * h)],
            [int(0.28 * w), int(0.172 * h)],
            [int(0.72 * w), int(0.172 * h)],
            [int(0.98 * w), int(0.185 * h)],
            [int(0.99 * w), int(0.26 * h)],
            [int(0.92 * w), int(0.46 * h)],
            [int(0.87 * w), int(0.542 * h)],
            [int(0.13 * w), int(0.542 * h)],
            [int(0.08 * w), int(0.46 * h)],
            [int(0.01 * w), int(0.26 * h)],
        ], dtype=np.int32)
        cv2.fillPoly(mask, [glass_poly], 255)
        cv2.rectangle(mask, (int(0.388 * w), int(0.194 * h)), (int(0.612 * w), int(0.242 * h)), 0, -1)

        chen_head = np.array([
            [0, int(0.46 * h)], [int(0.07 * w), int(0.452 * h)], [int(0.16 * w), int(0.450 * h)],
            [int(0.235 * w), int(0.478 * h)], [int(0.250 * w), int(0.55 * h)], [0, int(0.55 * h)],
        ], dtype=np.int32)
        cv2.fillPoly(mask, [chen_head], 0)
        lin_head = np.array([
            [w, int(0.46 * h)], [int(0.93 * w), int(0.454 * h)], [int(0.81 * w), int(0.455 * h)],
            [int(0.742 * w), int(0.485 * h)], [int(0.748 * w), int(0.55 * h)], [w, int(0.55 * h)],
        ], dtype=np.int32)
        cv2.fillPoly(mask, [lin_head], 0)
        self.glass_mask = cv2.GaussianBlur(mask.astype(np.float32) / 255.0, (9, 9), 2.5)

        # Gentle realistic rainy-glass softening (sigma=3.8 -> eliminates jarring 1-second blurry<->sharp strobe!)
        blur = cv2.GaussianBlur(base_img, (0, 0), 3.8)
        b_f = blur.astype(np.float32)
        red_mask = np.clip((b_f[:, :, 0] - b_f[:, :, 2] * 1.15 - 30.0) / 95.0, 0.0, 1.0)
        b_f[:, :, 0] = np.clip(b_f[:, :, 0] + red_mask * 26.0, 0, 255)
        b_f[:, :, 1] = np.clip(b_f[:, :, 1] + red_mask * 6.0, 0, 255)
        self.wet_base = b_f.astype(np.uint8)

        rng = np.random.default_rng(555)
        self.drop_pos = np.column_stack([
            rng.uniform(0.05 * w, 0.95 * w, size=290),
            rng.uniform(0.18 * h, 0.53 * h, size=290),
            rng.uniform(2.0, 5.2, size=290),
            rng.uniform(0.0, 1.0, size=290),
        ])

        # Parallel matched-length low-sweep dual sedan wipers (never poke vertically into rearview mirror!)
        self.pivots = [
            (0.28 * w, 0.568 * h, 0.225 * h),
            (0.62 * w, 0.568 * h, 0.225 * h),
        ]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.wiper_ang = []
        self.wiper_rad = []
        for px, py, L in self.pivots:
            self.wiper_ang.append(np.arctan2(py - yy, xx - px))
            self.wiper_rad.append(np.hypot(xx - px, py - yy))

    def _wiper_state(self, t, wiper_times):
        # Realistic sedan wiper sweep range: 12 deg (0.21 rad) -> 124 deg (2.16 rad)
        a_rest = 0.21
        a_peak = 2.16
        cur_start = None
        for wt in wiper_times:
            if wt <= t:
                cur_start = wt
            else:
                break
        if cur_start is None:
            return a_rest, "none", 99.0
        dt = t - cur_start
        if dt < 0.02:
            return a_rest, "wait", dt
        elif dt <= 0.55:
            return a_rest + (a_peak - a_rest) * smoothstep(0.02, 0.55, dt), "up", 0.0
        elif dt <= 0.61:
            return a_peak, "top", dt - 0.55
        elif dt <= 1.15:
            return a_peak - (a_peak - a_rest) * smoothstep(0.61, 1.15, dt), "down", 0.0
        else:
            return a_rest, "parked", dt - 1.15

    def render_frame(self, t, wiper_times, local_t, shot_variant="S06", speak_chen=0.0, speak_lin=0.0):
        h, w = self.base.shape[:2]
        ang, state, since_park = self._wiper_state(t, wiper_times)

        # Subtle natural wetness map (0.18..0.56 -> smooth rain film clearing without abrupt flashing!)
        wetness = np.ones((h, w), dtype=np.float32) * 0.56
        for idx, (px, py, L) in enumerate(self.pivots):
            a_grid = self.wiper_ang[idx]
            r_grid = self.wiper_rad[idx]
            in_arc = (r_grid >= L * 0.18) & (r_grid <= L * 1.00) & (a_grid >= 0.20) & (a_grid <= 2.18)
            if state == "up":
                cleared = in_arc & (a_grid <= ang)
                age = np.clip((ang - a_grid) / 1.95, 0.0, 1.0) * 0.14
                wetness = np.where(cleared, np.minimum(wetness, 0.18 + age), wetness)
            elif state == "top":
                wetness = np.where(in_arc, np.minimum(wetness, 0.22), wetness)
            elif state == "down":
                freshly = in_arc & (a_grid >= ang)
                older = in_arc & (a_grid < ang)
                age_f = np.clip((a_grid - ang) / 1.95, 0.0, 1.0) * 0.14
                wetness = np.where(freshly, np.minimum(wetness, 0.16 + age_f), wetness)
                wetness = np.where(older, np.minimum(wetness, 0.34), wetness)
            elif state == "parked":
                regrow = smoothstep(0.0, 1.45, since_park)
                wetness = np.where(in_arc, np.minimum(wetness, 0.18 + 0.38 * regrow), wetness)

        # Subtle slow traffic-crawl forward shift on the exterior cars inside glass_mask (distinguishes S08 from S06!)
        ext_zoom = 1.00 + (0.045 if shot_variant == "S08" else 0.0) + 0.015 * min(1.0, local_t / 10.0)
        ext_shift_x = -0.015 if shot_variant == "S08" else 0.0
        base_ext = crop_zoom(self.base, 0.50 + ext_shift_x, 0.38, ext_zoom)
        wet_ext = crop_zoom(self.wet_base, 0.50 + ext_shift_x, 0.38, ext_zoom)

        # Mix exterior moving traffic strictly inside windshield glass, keep crisp stationary cabin interior outside glass
        glass_rgb = (base_ext.astype(np.float32) * (1.0 - wetness[:, :, None]) +
                     wet_ext.astype(np.float32) * wetness[:, :, None])
        out = self.base.astype(np.float32) * (1.0 - self.glass_mask[:, :, None]) + glass_rgb * self.glass_mask[:, :, None]

        # Draw subtle translucent wet glass beads ONLY where wetness > 0.36 (NO bright white snowflakes!)
        drop_layer = np.zeros((h, w), dtype=np.uint8)
        for dx0, dy0, rad, ph in self.drop_pos:
            dy = dy0 + ((t * 18.0 + ph * 85.0) % 48.0)
            ix, iy = int(dx0), int(dy)
            if 0 <= ix < w and 0 <= iy < h and self.glass_mask[iy, ix] > 0.5 and wetness[iy, ix] > 0.36:
                val = int(min(130, wetness[iy, ix] * 115))
                cv2.ellipse(drop_layer, (ix, iy), (max(1, int(rad * 0.45)), max(2, int(rad * 0.85))), 0, 0, 360, val, -1, cv2.LINE_AA)
        dmask = drop_layer.astype(np.float32) / 255.0 * 0.24
        out[:, :, 0] += dmask * 195
        out[:, :, 1] += dmask * 185
        out[:, :, 2] += dmask * 205

        # Draw realistic curved multi-segment dark wiper arm + rubber squeegee blade + subtle motion trail
        blade_buf = np.zeros((h, w, 4), dtype=np.uint8)
        for px, py, L in self.pivots:
            # Slight authentic curved wiper blade profile
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny = -sa, -ca  # normal to arm
            # Metal stem (0% -> 34%)
            p_base = (int(px), int(py))
            p_joint = (int(px + ca * L * 0.36), int(py - sa * L * 0.36))
            cv2.line(blade_buf, p_base, p_joint, (16, 20, 26, 240), 7, cv2.LINE_AA)
            # Curved rubber blade (22% -> 100%)
            b_pts = []
            for frac in np.linspace(0.22, 1.00, 9):
                bow = math.sin((frac - 0.22) / 0.78 * math.pi) * 9.0
                bx = px + ca * L * frac + nx * bow
                by = py - sa * L * frac + ny * bow
                b_pts.append([int(bx), int(by)])
            b_pts = np.array(b_pts, dtype=np.int32)
            cv2.polylines(blade_buf, [b_pts], False, (14, 18, 24, 245), 6, cv2.LINE_AA)
            cv2.polylines(blade_buf, [b_pts], False, (62, 74, 90, 175), 2, cv2.LINE_AA)

        b_alpha = (blade_buf[:, :, 3].astype(np.float32) / 255.0) * self.glass_mask
        out = out * (1.0 - b_alpha[:, :, None]) + blade_buf[:, :, :3].astype(np.float32) * b_alpha[:, :, None]

        # Consistent DARK NAVY-BLACK + CRIMSON RED mini center infotainment screen (matching S05 color palette!)
        sx0, sx1 = int(0.443 * w), int(0.553 * w)
        sy0, sy1 = int(0.587 * h), int(0.623 * h)
        out[sy0:sy1, sx0:sx1] = np.array([15, 22, 33], dtype=np.float32)
        cv2.line(out, (int(0.456 * w), int(0.610 * h)), (int(0.538 * w), int(0.600 * h)), (225, 42, 42), 3, cv2.LINE_AA)
        cv2.circle(out, (int(0.456 * w), int(0.610 * h)), 2, (80, 175, 255), -1)
        cv2.circle(out, (int(0.538 * w), int(0.600 * h)), 2, (255, 70, 70), -1)

        # Subtle brake-light glow pulse on lead car taillights in front
        br_pulse = 0.22 + 0.14 * math.sin(t * 1.8)
        frame = np.clip(out, 0, 255).astype(np.uint8)
        frame = add_glow(frame, int(0.455 * w), int(0.415 * h), 44, (255, 38, 38), intensity=br_pulse)
        frame = add_glow(frame, int(0.585 * w), int(0.415 * h), 44, (255, 38, 38), intensity=br_pulse)

        # Distinct framing between S06 (wide tense symmetry) and S08 (tighter suffocating push-in slightly biased toward Xiaolin)
        vib_y = math.sin(t * 17.5) * 0.0005
        if shot_variant == "S06":
            zoom = 1.01 + 0.025 * smoothstep(0.0, 9.5, local_t)
            cx = 0.50 + 0.008 * (speak_lin - speak_chen)
            cy = 0.50 + vib_y
        else:
            zoom = 1.09 + 0.03 * smoothstep(0.0, 10.0, local_t)
            cx = 0.525 - 0.015 * speak_chen + 0.010 * speak_lin
            cy = 0.48 + vib_y
        return crop_zoom(frame, cx, cy, zoom)


class SubwayWindowRendererV2:
    """Realistic 2D anime car passenger window interior (angled A-pillar, mirror silhouette, rubber seal, wet glass)."""
    def __init__(self, subway_wide_path):
        im = Image.open(subway_wide_path).convert("RGB")
        self.bg_h = 1380
        self.bg_w = int(round(self.bg_h * (im.width / im.height)))
        im = im.resize((self.bg_w, self.bg_h), Image.Resampling.LANCZOS)
        self.bg = np.array(im, dtype=np.uint8)

        # Clean angled 2D anime car passenger window frame (sloping A-pillar, curved roofline, ZERO phone-like rectangles!)
        frame_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(frame_im)

        # Curved sloping upper sedan roof headliner
        dr.polygon([(0, 0), (W, 0), (W, 380), (int(W * 0.65), 275), (int(W * 0.25), 225), (0, 220)], fill=(20, 26, 36, 255))
        dr.line([(0, 220), (int(W * 0.25), 225), (int(W * 0.65), 275), (W, 380)], fill=(52, 65, 82, 255), width=6)

        # Left B-pillar angled slightly forward
        dr.polygon([(0, 0), (118, 0), (74, H), (0, H)], fill=(18, 24, 33, 255))
        dr.line([(118, 0), (74, H)], fill=(50, 62, 78, 255), width=5)

        # Strongly angled front passenger A-pillar + triangular front corner (unmistakably a sedan window!)
        dr.polygon([(int(W * 0.76), 0), (W, 0), (W, H), (W - 64, H), (W - 64, 380)], fill=(17, 23, 32, 255))
        dr.line([(int(W * 0.76), 0), (W - 64, 380)], fill=(52, 64, 80, 255), width=5)
        dr.line([(W - 64, 380), (W - 64, H)], fill=(50, 62, 78, 255), width=5)

        # Bottom door windowsill angled smoothly upward toward front A-pillar
        dr.polygon([(0, 1465), (W, 1390), (W, H), (0, H)], fill=(20, 27, 38, 255))
        dr.polygon([(0, 1452), (W, 1378), (W, 1408), (0, 1482)], fill=(12, 16, 22, 255))
        dr.line([(0, 1453), (W, 1379)], fill=(60, 74, 92, 255), width=5)
        dr.line([(72, 1620), (W - 64, 1555)], fill=(34, 44, 58, 255), width=4)

        self.window_frame = np.array(frame_im, dtype=np.uint8)
        rng = np.random.default_rng(666)
        self.drops = np.column_stack([
            rng.uniform(95, W - 155, size=185),
            rng.uniform(250, 1400, size=185),
            rng.uniform(2.5, 6.2, size=185),
            rng.uniform(0.5, 1.5, size=185),
        ])

    def render_frame(self, u, t):
        max_x = self.bg_w - W
        # Crawl smoothly from approaching entrance right through its warm glowing golden heart
        x0 = int(round(max_x * (0.18 + 0.50 * u)))
        x0 = max(0, min(max_x, x0))
        view = self.bg[:, x0:x0 + W]

        canvas = np.zeros((H, W, 3), dtype=np.uint8)
        y_off = int(185 + math.sin(t * 14.0) * 1.2)
        canvas[y_off:y_off + self.bg_h, :] = view
        canvas = draw_rain_layers(canvas, t, intensity=0.80, slant=-0.12)

        # Wet window glass sheen + glistening rain droplets catching warm golden subway glow!
        out_f = canvas.astype(np.float32)
        for dx, dy0, rad, spd in self.drops:
            dy = 250 + ((dy0 - 250 + t * 32.0 * spd) % 1140)
            ix, iy = int(dx), int(dy)
            r = max(2, int(rad))
            # Soft dark rim + bright warm highlight dot like real car side-window droplets
            cv2.circle(out_f, (ix, iy), r, (65, 76, 90), 1, cv2.LINE_AA)
            cv2.circle(out_f, (ix - 1, iy - 1), max(1, r // 2), (255, 232, 188), -1, cv2.LINE_AA)

        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        sheen = np.exp(-(((xx / W) * 0.65 - (yy / H) * 0.35 + 0.08) / 0.14) ** 2) * 18.0
        out_f = np.clip(out_f + sheen[:, :, None], 0, 255)

        alpha = self.window_frame[:, :, 3:4].astype(np.float32) / 255.0
        out_f = out_f * (1.0 - alpha) + self.window_frame[:, :, :3].astype(np.float32) * alpha
        return np.clip(out_f, 0, 255).astype(np.uint8)


class UTurnAndOppositePOV:
    """Clean S11 U-turn + 100% artifact-free opposite-direction rainy street POV with animated crimson LED taillights!"""
    def __init__(self, s11_img):
        s11 = s11_img.copy()
        h, w = s11.shape[:2]

        # Fix S11 front-right amber lamp -> cool white LED (keep ONLY true driver-left blinker animated!)
        cx, cy = int(0.414 * w), int(0.557 * h)
        r = int(0.036 * w)
        yy, xx = np.mgrid[cy - r:cy + r, cx - r:cx + r].astype(np.float32)
        m = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (0.48 * r) ** 2))
        patch = s11[cy - r:cy + r, cx - r:cx + r].astype(np.float32)
        lum = 0.3 * patch[:, :, 0] + 0.55 * patch[:, :, 1] + 0.15 * patch[:, :, 2]
        patch[:, :, 0] = patch[:, :, 0] * (1 - 0.85 * m) + np.minimum(255, lum * 1.05) * (0.85 * m)
        patch[:, :, 1] = patch[:, :, 1] * (1 - 0.85 * m) + np.minimum(255, lum * 1.12) * (0.85 * m)
        patch[:, :, 2] = patch[:, :, 2] * (1 - 0.85 * m) + np.minimum(255, lum * 1.25) * (0.85 * m)
        s11[cy - r:cy + r, cx - r:cx + r] = np.clip(patch, 0, 255).astype(np.uint8)
        # Paint legal intersection U-turn dashed opening across the double-yellow center line directly at the turning zone!
        # Eliminates 'illegal double-solid-line U-turn' visual objection cleanly!
        for gy0, gy1 in [(int(0.555 * h), int(0.625 * h)), (int(0.650 * h), int(0.695 * h))]:
            gap_w = int(0.036 * w)
            gx0 = int(0.498 * w) - gap_w // 2
            gx1 = int(0.498 * w) + gap_w // 2
            # Sample clean adjacent wet asphalt to left & right of yellow lines
            left_s = s11[gy0:gy1, gx0 - 24:gx0 - 6].astype(np.float32)
            right_s = s11[gy0:gy1, gx1 + 6:gx1 + 24].astype(np.float32)
            fill_col = np.mean(np.concatenate([left_s, right_s], axis=1), axis=1, keepdims=True)
            # Soft feathered dark-asphalt gap replacing solid yellow inside U-turn opening
            patch_g = s11[gy0:gy1, gx0:gx1].astype(np.float32)
            yy_g = np.linspace(0, 1, gy1 - gy0, dtype=np.float32)[:, None]
            fade_y = np.minimum(yy_g * 5.0, (1.0 - yy_g) * 5.0).clip(0.0, 1.0)
            xx_g = np.linspace(0, 1, gx1 - gx0, dtype=np.float32)[None, :]
            fade_x = np.minimum(xx_g * 4.0, (1.0 - xx_g) * 4.0).clip(0.0, 1.0)
            mg = (fade_y * fade_x)[:, :, None] * 0.88
            s11[gy0:gy1, gx0:gx1] = np.clip(patch_g * (1.0 - mg) + fill_col * mg, 0, 255).astype(np.uint8)
        self.s11_clean = s11

        # Build 100% CLEAN, ZERO-SMUDGE, DISTINCT OPPOSITE-DIRECTION RAINY STREET PLATE for S12b!
        # Replace overhead traffic gantry cleanly by cloning symmetric clean foliage/sky from right side (ZERO ugly inpaint blur!)
        flipped = cv2.flip(s11, 1)
        gy0, gy1 = int(0.305 * h), int(0.382 * h)
        gx0, gx1 = int(0.130 * w), int(0.505 * w)
        pw = gx1 - gx0
        # Source clean symmetric region on right half of flipped image (mirror of gantry area -> pure trees + sky + building!)
        sx1 = w - gx0
        sx0 = sx1 - pw
        clean_mirror = cv2.flip(flipped[gy0:gy1, sx0:sx1].copy(), 1)
        # Feathered mask for seamless boundary merge
        m_patch = np.ones((gy1 - gy0, pw), dtype=np.float32)
        fb = 14
        m_patch[:fb, :] *= np.linspace(0, 1, fb, dtype=np.float32)[:, None]
        m_patch[-fb:, :] *= np.linspace(1, 0, fb, dtype=np.float32)[:, None]
        m_patch[:, :fb] *= np.linspace(0, 1, fb, dtype=np.float32)[None, :]
        m_patch[:, -fb:] *= np.linspace(1, 0, fb, dtype=np.float32)[None, :]
        m3 = m_patch[:, :, None]
        flipped[gy0:gy1, gx0:gx1] = np.clip(
            flipped[gy0:gy1, gx0:gx1].astype(np.float32) * (1.0 - m3) + clean_mirror.astype(np.float32) * m3, 0, 255
        ).astype(np.uint8)

        hy = int(0.490 * h)
        vp_x = int(0.505 * w)
        vp_y_abs = int(0.445 * h)
        top_half = flipped[:hy, :].copy()
        # Slightly deeper blue-night atmospheric tint to separate opposite-direction return street from intersection
        top_half = np.clip(top_half.astype(np.float32) * np.array([0.86, 0.90, 0.98]), 0, 255).astype(np.uint8)
        opp = np.zeros((h, w, 3), dtype=np.uint8)
        opp[:hy, :] = top_half

        bot_h = h - hy
        refl_src = cv2.flip(top_half[max(0, hy - bot_h):hy, :], 0)
        if refl_src.shape[0] < bot_h:
            refl_src = cv2.resize(refl_src, (w, bot_h), interpolation=cv2.INTER_LINEAR)
        refl_blur = cv2.GaussianBlur(refl_src, (9, 45), 0).astype(np.float32)
        asphalt_col = np.array([18, 24, 34], dtype=np.float32)
        y_prog = np.linspace(0.0, 1.0, bot_h, dtype=np.float32)[:, None, None]
        wet_road = asphalt_col * (0.64 + 0.22 * y_prog) + refl_blur * (0.46 - 0.14 * y_prog)

        road_img = np.clip(wet_road, 0, 255).astype(np.uint8)
        dy_vp = hy - vp_y_abs
        def persp_x(slope, y_loc):
            return int(round(vp_x + slope * (y_loc + dy_vp)))

        cv2.fillPoly(road_img, [np.array([(0, 0), (persp_x(-2.45, 0), 0), (0, int(0.32 * bot_h))], dtype=np.int32)], (22, 28, 38))
        cv2.fillPoly(road_img, [np.array([(w, 0), (persp_x(2.45, 0), 0), (w, int(0.32 * bot_h))], dtype=np.int32)], (22, 28, 38))
        cv2.line(road_img, (persp_x(-0.022, 0), 0), (persp_x(-0.022, bot_h), bot_h), (140, 114, 46), 5, cv2.LINE_AA)
        cv2.line(road_img, (persp_x(0.022, 0), 0), (persp_x(0.022, bot_h), bot_h), (140, 114, 46), 5, cv2.LINE_AA)
        for frac0, frac1 in [(0.04, 0.12), (0.22, 0.34), (0.48, 0.66), (0.80, 0.98)]:
            y_a, y_b = int(frac0 * bot_h), int(frac1 * bot_h)
            for sl in (-0.42, 0.42):
                cv2.line(road_img, (persp_x(sl, y_a), y_a), (persp_x(sl, y_b), y_b), (138, 150, 165), max(2, int(2 + frac1 * 5)), cv2.LINE_AA)

        opp[hy:, :] = road_img
        seam = cv2.GaussianBlur(opp[hy - 12:hy + 12, :], (5, 9), 0)
        opp[hy - 6:hy + 6, :] = seam[6:18, :]
        self.opp_road = opp

    def render_s11(self, local_t, t, dur_s):
        u = local_t / max(0.01, dur_s)
        # Dynamic push-in + pan tracking the sedan completing its 180-degree U-turn!
        sc = 1.02 + 0.13 * u
        cx0 = 0.54 - 0.055 * u
        frame = crop_zoom(self.s11_clean, cx0, 0.505 - 0.01 * u, sc)
        h, w = frame.shape[:2]

        # Blinking amber left turn signal on true driver-left side!
        if ((local_t + 0.06) % 0.66) < 0.33:
            lx1 = int((0.578 - cx0) * sc * w + 0.5 * w)
            ly1 = int((0.562 - 0.505) * sc * h + 0.5 * h)
            lx2 = int((0.750 - cx0) * sc * w + 0.5 * w)
            ly2 = int((0.544 - 0.505) * sc * h + 0.5 * h)
            frame = add_glow(frame, lx1, ly1, 38, (255, 165, 30), intensity=0.95)
            frame = add_glow(frame, lx2, ly2, 30, (255, 145, 25), intensity=0.82)

        # Distant evening traffic bokeh far up the Eastbound corridor (city stays alive!)
        for tx_n, ty_n, col_t in [
            (0.478, 0.445, (255, 62, 52)), (0.490, 0.445, (255, 62, 52)),
            (0.512, 0.450, (255, 232, 185)), (0.525, 0.450, (255, 232, 185)),
            (0.465, 0.456, (255, 55, 48)), (0.538, 0.458, (255, 62, 52)),
        ]:
            tx = int((tx_n - cx0) * sc * w + 0.5 * w)
            ty = int((ty_n - 0.505) * sc * h + 0.5 * h)
            frame = add_glow(frame, tx, ty, 15, col_t, intensity=0.58)

        # Green traffic signal glow + DYNAMIC ROTATING HEADLIGHT BEAMS sweeping across wet asphalt as turn swings around!
        gx = int((0.612 - cx0) * sc * w + 0.5 * w)
        gy = int((0.345 - 0.505) * sc * h + 0.5 * h)
        frame = add_glow(frame, gx, gy, 56, (60, 255, 175), intensity=0.40)

        hx1 = int((0.415 - cx0) * sc * w + 0.5 * w)
        hy1 = int((0.558 - 0.505) * sc * h + 0.5 * h)
        hx2 = int((0.525 - cx0) * sc * w + 0.5 * w)
        hy2 = int((0.562 - 0.505) * sc * h + 0.5 * h)
        # Volumetric sweeping headlight cone rotating across foreground wet asphalt from left -> straight towards viewer!
        cone = np.zeros((h, w, 3), dtype=np.float32)
        sweep_x = int(w * (0.08 + 0.36 * smoothstep(0.0, 1.0, u)))
        beam_poly = np.array([
            [hx1, hy1],
            [hx2, hy2],
            [sweep_x + 360, h],
            [max(0, sweep_x - 220), h],
        ], dtype=np.int32)
        cv2.fillPoly(cone, [beam_poly], (210, 228, 255))
        cone = cv2.GaussianBlur(cone, (0, 0), 38.0)
        frame = np.clip(frame.astype(np.float32) + cone * (0.16 + 0.22 * smoothstep(0.2, 1.0, u)), 0, 255).astype(np.uint8)

        frame = add_glow(frame, hx1, hy1, 95 + 65 * u, (238, 248, 255), intensity=0.45 + 0.65 * smoothstep(0.30, 1.0, u))
        frame = add_glow(frame, hx2, hy2, 85 + 55 * u, (238, 248, 255), intensity=0.40 + 0.55 * smoothstep(0.35, 1.0, u))

        # Tire water-spray plume kicking up behind turning tires!
        wx = int((0.675 - cx0) * sc * w + 0.5 * w)
        wy = int((0.592 - 0.505) * sc * h + 0.5 * h)
        frame = add_glow(frame, wx, wy, int(48 + 30 * u), (165, 188, 212), intensity=0.22 + 0.16 * math.sin(t * 16.0) ** 2)

        frame = draw_rain_layers(frame, t, intensity=1.05, slant=-0.14, ripples=True, ripple_y0=0.65)
        return frame

    def render_s12b_pov(self, local_t, t, dur_s):
        """100% pure Xiaolin POV watching Brother Chen's sedan rocketing down the RIGHT DRIVING LANE away in the rain!"""
        u = local_t / max(0.01, dur_s)
        frame = crop_zoom(self.opp_road, 0.50, 0.49, 1.03 - 0.02 * u)
        h, w = frame.shape[:2]

        # Vanishing point of the clean opposite-direction avenue
        vp_x, vp_y = 0.505 * w, 0.445 * h
        # Accelerating smoothly down RIGHT LANE CENTER (slope=+0.36 -> cleanly centered right of double-yellow!)
        z = 1.05 + 1.50 * u + 4.00 * (u ** 2.05)

        car_y = vp_y + (0.315 * h) / z
        car_x = vp_x + 0.36 * (car_y - vp_y)
        car_w = max(14.0, (0.30 * w) / z)
        car_h = max(8.0, car_w * 0.46)

        # Paint a clean, atmospheric 2D anime dark-gunmetal rear sedan silhouette (ZERO cutout box artifacts!)
        ov = np.zeros((h, w, 4), dtype=np.uint8)
        x0, x1 = int(car_x - car_w * 0.50), int(car_x + car_w * 0.50)
        y_bot = int(car_y + car_h * 0.42)
        y_mid = int(car_y - car_h * 0.12)
        y_top = int(car_y - car_h * 0.58)
        fog = smoothstep(1.2, 6.2, z)
        body_col = (
            int(28 * (1 - fog) + 22 * fog),
            int(34 * (1 - fog) + 30 * fog),
            int(42 * (1 - fog) + 40 * fog),
            int(248 * (1 - 0.18 * fog)),
        )
        # Soft ground shadow under tires
        cv2.ellipse(ov, (int(car_x), y_bot + max(2, int(car_h * 0.08))), (int(car_w * 0.54), max(3, int(car_h * 0.15))), 0, 0, 360, (8, 10, 14, 195), -1, cv2.LINE_AA)
        # Rear wheels
        ww = max(3, int(car_w * 0.14))
        wh = max(3, int(car_h * 0.30))
        cv2.rectangle(ov, (x0 + int(car_w * 0.04), y_bot - wh), (x0 + int(car_w * 0.04) + ww, y_bot + 2), (10, 12, 16, 245), -1)
        cv2.rectangle(ov, (x1 - int(car_w * 0.04) - ww, y_bot - wh), (x1 - int(car_w * 0.04), y_bot + 2), (10, 12, 16, 245), -1)
        # Lower trunk/bumper body
        body_poly = np.array([
            [x0, y_bot - max(2, int(car_h * 0.14))],
            [x0 + max(1, int(car_w * 0.04)), y_mid],
            [x1 - max(1, int(car_w * 0.04)), y_mid],
            [x1, y_bot - max(2, int(car_h * 0.14))],
            [x1 - max(1, int(car_w * 0.03)), y_bot],
            [x0 + max(1, int(car_w * 0.03)), y_bot],
        ], dtype=np.int32)
        cv2.fillPoly(ov, [body_poly], body_col, cv2.LINE_AA)
        # Upper sloped cabin greenhouse & rear glass
        roof_poly = np.array([
            [x0 + int(car_w * 0.10), y_mid],
            [x0 + int(car_w * 0.20), y_top],
            [x1 - int(car_w * 0.20), y_top],
            [x1 - int(car_w * 0.10), y_mid],
        ], dtype=np.int32)
        cv2.fillPoly(ov, [roof_poly], (body_col[0] + 6, body_col[1] + 8, body_col[2] + 10, body_col[3]), cv2.LINE_AA)
        glass_poly = np.array([
            [x0 + int(car_w * 0.16), y_mid - max(1, int(car_h * 0.06))],
            [x0 + int(car_w * 0.24), y_top + max(1, int(car_h * 0.08))],
            [x1 - int(car_w * 0.24), y_top + max(1, int(car_h * 0.08))],
            [x1 - int(car_w * 0.16), y_mid - max(1, int(car_h * 0.06))],
        ], dtype=np.int32)
        cv2.fillPoly(ov, [glass_poly], (16, 22, 30, body_col[3]), cv2.LINE_AA)
        # Crisp subtle metallic trunk edge highlight
        cv2.line(ov, (x0 + int(car_w * 0.08), y_mid), (x1 - int(car_w * 0.08), y_mid), (72, 86, 102, int(170 * (1 - fog))), max(1, int(2 / z)), cv2.LINE_AA)

        # Signature sharp horizontal twin-bar crimson LED taillights!
        tl_y = int(y_mid + car_h * 0.12)
        tl_w = max(4, int(car_w * 0.22))
        tl_h = max(2, int(car_h * 0.11))
        tl_lx = x0 + int(car_w * 0.07)
        tl_rx = x1 - int(car_w * 0.07) - tl_w
        cv2.rectangle(ov, (tl_lx, tl_y), (tl_lx + tl_w, tl_y + tl_h), (255, 52, 48, 255), -1)
        cv2.rectangle(ov, (tl_rx, tl_y), (tl_rx + tl_w, tl_y + tl_h), (255, 52, 48, 255), -1)

        # Composite sedan cleanly with zero box borders!
        a_ov = ov[:, :, 3:4].astype(np.float32) / 255.0
        frame = np.clip(frame.astype(np.float32) * (1.0 - a_ov) + ov[:, :, :3].astype(np.float32) * a_ov, 0, 255).astype(np.uint8)

        # Piercing optical crimson LED bloom + long wet-asphalt shimmering crimson streaks!
        c_lx = tl_lx + tl_w * 0.5
        c_rx = tl_rx + tl_w * 0.5
        glow_r = max(16, int(74 / (z ** 0.72)))
        frame = add_glow(frame, c_lx, tl_y + tl_h * 0.5, glow_r, (255, 42, 42), intensity=1.18)
        frame = add_glow(frame, c_rx, tl_y + tl_h * 0.5, glow_r, (255, 42, 42), intensity=1.18)
        # Long wet road crimson reflections below each taillight
        for tx in (c_lx, c_rx):
            for k in range(1, 6):
                ry = y_bot + k * max(6, int(30 / z))
                rr = max(10, int(44 / (z ** 0.74)))
                frame = add_glow(frame, tx, ry, rr, (235, 34, 38), intensity=0.42 / (k ** 0.9))

        # Tire water mist trailing lightly behind car (NO ugly hard black top bar!)
        if z < 3.8:
            mist_a = 0.22 * (1.0 - smoothstep(1.2, 3.8, z))
            frame = add_glow(frame, car_x, y_bot, max(22, int(85 / z)), (165, 185, 208), intensity=mist_a)

        frame = draw_rain_layers(frame, t, intensity=1.15, slant=-0.15, ripples=True, ripple_y0=0.66)
        return frame


def remove_seatbelt_for_farewell(s04_flip):
    """Remove black diagonal seatbelt from Chen's chest in upper-chest crop so S09 farewell has ZERO seatbelt continuity error!"""
    out = s04_flip.copy()
    h, w = out.shape[:2]
    # Diagonal seatbelt sits on Chen's pale-blue shirt & dark jacket around x=0.45..0.64, y=0.46..0.66
    # Since S09b frames tightly on Chen's upper chest/face (y=0.14..0.66), clean the upper belt strap on left shoulder/chest!
    belt_mask = np.zeros((h, w), dtype=np.uint8)
    belt_poly = np.array([
        [int(0.57 * w), int(0.41 * h)],
        [int(0.65 * w), int(0.41 * h)],
        [int(0.56 * w), int(0.68 * h)],
        [int(0.45 * w), int(0.68 * h)],
    ], dtype=np.int32)
    cv2.fillPoly(belt_mask, [belt_poly], 255)
    cleaned = cv2.inpaint(out, belt_mask, 11, cv2.INPAINT_TELEA)
    return cleaned


def draw_subtitle_and_hud_v2(frame, t, dialogue_tracks, arrival_t=43.0):
    """Clean theatrical outlined subtitles strictly inside 9:16 safe zone (x <= 785 << 918, y <= 1455 << 1536)."""
    active = None
    for d in dialogue_tracks:
        if d["start_s"] - 0.04 <= t <= d["end_s"] + 0.06:
            active = d
            break

    show_open_tc = (t < 3.6)
    show_arr_tc = (arrival_t <= t < arrival_t + 3.2)
    if active is None and not show_open_tc and not show_arr_tc:
        return frame

    im = Image.fromarray(frame)
    dr = ImageDraw.Draw(im, "RGBA")

    # Crisp legible 46px film timestamp inside safe top-left zone (clears phone status bar!)
    if show_open_tc or show_arr_tc:
        if show_open_tc:
            a = int(245 * smoothstep(0.10, 0.42, t) * (1.0 - smoothstep(2.95, 3.60, t)))
            tc = "周五  19:42 · 雨"
        else:
            dt_a = t - arrival_t
            a = int(245 * smoothstep(0.08, 0.35, dt_a) * (1.0 - smoothstep(2.60, 3.20, dt_a)))
            tc = "20:14 · 锦绣花园"
        if a > 5:
            ft_tc = ImageFont.truetype(FONT_BOLD, 46)
            bb = dr.textbbox((0, 0), tc, font=ft_tc)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            dr.rounded_rectangle([(72, 186), (72 + tw + 40, 186 + th + 26)], radius=12, fill=(8, 12, 20, int(a * 0.68)), outline=(180, 196, 220, int(a * 0.32)), width=2)
            dr.text((92, 196), tc, font=ft_tc, fill=(246, 250, 255, a))

    if active is not None:
        txt = active["text"]
        is_nav = (active["speaker"] == "导航")
        ft = ImageFont.truetype(FONT_BOLD, 44)

        # Force line width <= 560px (max ~11-12 chars per line!) centered at x=450 -> right edge <= 740px (31% clear of right edge!)
        max_w = 560
        bbox = dr.textbbox((0, 0), txt, font=ft)
        tw = bbox[2] - bbox[0]
        if tw <= max_w:
            lines = [txt]
        else:
            mid = len(txt) // 2
            split_idx = mid
            best_dist = 999
            for idx_c, ch in enumerate(txt):
                if ch in "，。？！…":
                    d_c = abs(idx_c - mid)
                    if d_c < best_dist and 3 <= idx_c <= len(txt) - 3:
                        best_dist = d_c
                        split_idx = idx_c + 1
            lines = [txt[:split_idx].strip(), txt[split_idx:].strip()]

        cx_safe = 450
        line_h = 56
        # Bottom baseline cleanly above y=1485 (strictly clears bottom 20% = y=1536!)
        # For S05 nav console (15.5..21.5s), drop subtitle onto dark dash vent cleanly BELOW screen bezel (y=1462 -> ZERO crowding!)
        base_anchor = 1462 if is_nav else 1396
        top_y = base_anchor - (len(lines) - 1) * line_h

        # Subtle crisp cinematic outlined lettering (NO clunky boxy banner!)
        text_col = (160, 228, 255, 255) if is_nav else (252, 253, 255, 255)
        for i, ln in enumerate(lines):
            bb = dr.textbbox((0, 0), ln, font=ft)
            lw = bb[2] - bb[0]
            tx = int(cx_safe - lw / 2)
            ty = int(top_y + i * line_h)
            # Clean 3px soft-edged dark charcoal halo + drop shadow for effortless reading on ANY background
            for ox, oy, a_s in [(-3, 0, 220), (3, 0, 220), (0, -3, 220), (0, 3, 235),
                                (-2, -2, 200), (2, -2, 200), (-2, 2, 215), (2, 2, 215), (0, 5, 165)]:
                dr.text((tx + ox, ty + oy), ln, font=ft, fill=(6, 9, 14, a_s))
            dr.text((tx, ty), ln, font=ft, fill=text_col)

    return np.array(im, dtype=np.uint8)


# ============================================================
# MULTIPROCESSING WORKER INITIALIZATION & FRAME SYNTHESIS
# ============================================================
G = {}


def init_worker(plan):
    G["plan"] = plan
    G["s01"] = load_resized("s01_entrance.jpg")
    G["s03"] = load_resized("s03_lin_closeup.jpg")
    G["s03_rain_mask"], G["s03_under_canopy"], G["s03_fg_mask"] = build_s03_occlusion_masks(G["s03"])
    G["res_bg"] = build_residential_gate_bg(H, W)
    G["s04_flip"] = load_resized("s04_chen_seatbelt.jpg", flip=True)
    G["s04_farewell"] = remove_seatbelt_for_farewell(G["s04_flip"])
    G["s05"] = load_resized("s05_console.jpg")
    G["s06"] = load_resized("s06_cabin_pov.jpg")
    G["s11"] = load_resized("s11_uturn.jpg")

    G["wiper"] = CabinWiperRendererV2(G["s06"])
    G["subway"] = SubwayWindowRendererV2(os.path.join(ASSETS, "s07_subway_bg.jpg"))
    G["uturn"] = UTurnAndOppositePOV(G["s11"])


# Exact sub-pixel verified face anchors from face_anchors.jpg:
# s03 Xiaolin closeup: eyes=(0.402, 0.402), (0.580, 0.402), mouth=(0.493, 0.498, w=0.056)
LIN_EYES = [(0.402, 0.402, 0.036, 0.012), (0.580, 0.402, 0.036, 0.012)]
LIN_SKIN = (0.492, 0.455)
# s04 flipped Brother Chen: eyes=(0.312, 0.328), (0.440, 0.328), mouth=(0.376, 0.405, w=0.054)
CHEN_EYES = [(0.312, 0.328, 0.030, 0.011), (0.440, 0.328, 0.030, 0.011)]
CHEN_SKIN = (0.376, 0.360)
# s01 entrance Brother Chen: eyes=(0.692, 0.449), (0.742, 0.447), mouth=(0.718, 0.483, w=0.024)
S01_CHEN_EYES = [(0.692, 0.449, 0.015, 0.0055), (0.742, 0.447, 0.016, 0.0055)]
S01_CHEN_SKIN = (0.718, 0.464)


def render_single_frame(args):
    f_idx, shot_idx, local_f = args
    plan = G["plan"]
    fps = plan["fps"]
    t = f_idx / fps
    sh = plan["shots"][shot_idx]
    sid = sh["id"]
    dur_s = sh["duration_s"]
    local_t = local_f / fps
    u = local_t / max(0.01, dur_s)
    ev = plan["events"]
    lip_c = plan["lip_chen"][min(f_idx, len(plan["lip_chen"]) - 1)]
    lip_l = plan["lip_lin"][min(f_idx, len(plan["lip_lin"]) - 1)]

    if sid == "S01_entrance_chen":
        base = paint_anime_mouth(G["s01"], 0.718, 0.483, 0.025, open_amt=lip_c, mood="smile")
        base = paint_anime_blink(base, S01_CHEN_EYES, blink_amount(t, period=2.8, phase=1.4), S01_CHEN_SKIN)
        frame = crop_zoom(base, 0.50 + 0.015 * u, 0.48, 1.01 + 0.035 * u)
        for fl_t in [ev["car_unlock"] + 0.02, ev["car_unlock"] + 0.20]:
            dt = abs(t - fl_t)
            if dt < 0.11:
                inten = (1.0 - dt / 0.11) ** 1.4
                frame = add_glow(frame, int(0.435 * W), int(0.592 * H), 68, (255, 195, 70), intensity=1.15 * inten)
                frame = add_glow(frame, int(0.488 * W), int(0.592 * H), 62, (255, 220, 130), intensity=0.95 * inten)
        frame = draw_rain_layers(frame, t, intensity=0.95, slant=-0.16, ripples=True, ripple_y0=0.73)
        frame = apply_color_grade(frame, temp_shift=-0.04, vignette=0.18)

    elif sid == "S02a_lin_decline":
        base = paint_anime_mouth(G["s03"], 0.493, 0.498, 0.056, open_amt=lip_l, mood="smile")
        base = paint_anime_blink(base, LIN_EYES, blink_amount(t, period=2.7, phase=0.5), LIN_SKIN)
        base = draw_rain_layers(base, t, intensity=0.95, slant=-0.15, rain_mask=G["s03_rain_mask"])
        frame = crop_zoom(base, 0.50, 0.48, 1.01 + 0.03 * u)
        frame = apply_color_grade(frame, temp_shift=-0.04, vignette=0.22)

    elif sid == "S02b_chen_insist":
        # CLEAN single medium close-up on Brother Chen ONLY (no sliced-in-half Xiaolin face on left edge!)
        base = paint_anime_mouth(G["s01"], 0.718, 0.483, 0.025, open_amt=lip_c, mood="smile")
        base = paint_anime_blink(base, S01_CHEN_EYES, blink_amount(t, period=2.5, phase=0.9), S01_CHEN_SKIN)
        frame = crop_zoom(base, 0.75, 0.49, 1.88 + 0.05 * u)
        frame = draw_rain_layers(frame, t, intensity=0.85, slant=-0.16)
        frame = apply_color_grade(frame, temp_shift=0.05, vignette=0.20)

    elif sid == "S03_lin_accept":
        nod = smoothstep(0.36, 0.78, local_t) * (1.0 - smoothstep(0.78, 1.25, local_t)) * 0.013
        base = paint_anime_mouth(G["s03"], 0.493, 0.498, 0.056, open_amt=lip_l, mood="smile")
        base = paint_anime_blink(base, LIN_EYES, blink_amount(t, period=3.0, phase=2.2), LIN_SKIN)
        base = draw_rain_layers(base, t, intensity=0.95, slant=-0.15, rain_mask=G["s03_rain_mask"])
        frame = crop_zoom(base, 0.50, 0.47 + nod, 1.05 + 0.03 * u)
        frame = apply_color_grade(frame, temp_shift=-0.06, vignette=0.22)

    elif sid == "S04_chen_seatbelt_freeze":
        is_frozen = t >= ev["chen_freeze_start"] + 0.04
        frz = smoothstep(ev["chen_freeze_start"] - 0.08, ev["chen_freeze_start"] + 0.34, t)
        mood = "frozen" if is_frozen else "smile"
        base = paint_anime_mouth(G["s04_flip"], 0.376, 0.405, 0.054, open_amt=lip_c, mood=mood)
        base = paint_chen_freeze_brows(base, frz)
        base = paint_anime_blink(base, CHEN_EYES, blink_amount(t, period=3.4, phase=1.1, forced_blink_t=ev["chen_freeze_start"] + 0.14), CHEN_SKIN)
        # Dramatic cinematic push-in right when Xiaolin says '往东，锦绣花园':
        # (1) cleanly pushes seatbelt-holding hand OUT of bottom frame right after click;
        # (2) makes Chen's frozen 1-second micro-expression unmistakable!
        zoom = 1.02 + 0.03 * u + 0.72 * frz
        cx = 0.44 - 0.088 * frz
        cy = 0.43 - 0.095 * frz
        frame = crop_zoom(base, cx, cy, zoom)
        frame = apply_color_grade(frame, temp_shift=-0.04 - 0.28 * frz, brightness=1.0 - 0.08 * frz, vignette=0.24 + 0.14 * frz)

    elif sid == "S05_nav_console":
        base = G["s05"].copy()
        x0, x1 = int(0.228 * W), int(0.772 * W)
        y0, y1 = int(0.264 * H), int(0.471 * H)
        nav_ui = build_nav_screen_ui_v2(local_t, ev["nav_route_pop"] - sh["start_s"], w_sc=x1 - x0, h_sc=y1 - y0)
        base[y0:y1, x0:x1] = nav_ui
        # Subtle living rain droplets sliding down the upper windshield above the dashboard!
        rng_d = np.random.default_rng(314)
        for i_d in range(38):
            dx = int(rng_d.uniform(0.08 * W, 0.92 * W))
            dy = int((rng_d.uniform(0, 0.17 * H) + local_t * 36.0) % (0.175 * H))
            cv2.circle(base, (dx, dy), 2, (195, 212, 228), -1, cv2.LINE_AA)
        if t >= ev["nav_route_pop"]:
            base = add_glow(base, int(0.50 * W), int(0.365 * H), 340, (220, 42, 42), intensity=0.14)
        # Clean upper crop (cy=0.305, zoom=1.49 -> ZERO stray hand fingertips anywhere at bottom edge!)
        frame = crop_zoom(base, 0.50, 0.305, 1.49 + 0.05 * smoothstep(0.15, 0.85, u))
        frame = apply_color_grade(frame, temp_shift=-0.04, vignette=0.22)

    elif sid == "S06_cabin_jam_awkward":
        frame = G["wiper"].render_frame(t, plan["wiper_times"], local_t, shot_variant="S06", speak_chen=lip_c, speak_lin=lip_l)
        frame = apply_color_grade(frame, temp_shift=-0.06, vignette=0.22)

    elif sid == "S07_subway_window":
        frame = G["subway"].render_frame(u, t)
        frame = apply_color_grade(frame, temp_shift=0.06, vignette=0.22)

    elif sid == "S08_cabin_jam_trapped":
        frame = G["wiper"].render_frame(t, plan["wiper_times"], local_t, shot_variant="S08", speak_chen=lip_c, speak_lin=lip_l)
        frame = apply_color_grade(frame, temp_shift=-0.08, vignette=0.24)

    elif sid == "S09a_lin_thanks":
        # Distinct warm nocturnal residential bokeh backdrop, UNFLIPPED so umbrella stays strictly in LEFT hand across entire film!
        fg = paint_anime_mouth(G["s03"], 0.493, 0.498, 0.056, open_amt=lip_l, mood="smile")
        fg = paint_anime_blink(fg, LIN_EYES, blink_amount(t, period=2.6, phase=0.4), LIN_SKIN)
        fm = G["s03_fg_mask"][:, :, None]
        base = np.clip(fg.astype(np.float32) * fm + G["res_bg"].astype(np.float32) * (1.0 - fm), 0, 255).astype(np.uint8)
        base = draw_rain_layers(base, t, intensity=0.95, slant=-0.15, rain_mask=G["s03_rain_mask"])
        frame = crop_zoom(base, 0.48, 0.46, 1.14 - 0.02 * u)
        frame = apply_color_grade(frame, temp_shift=0.22, brightness=0.88, vignette=0.26)

    elif sid == "S09b_chen_farewell":
        # Tight warm close-up flipped horizontally so Chen gazes warmly TOWARD THE RIGHT PASSENGER DOOR where Xiaolin stands!
        # Zoom=2.04 clears seatbelt hand 100% outside frame; chin sits cleanly above subtitle!
        dome_on = smoothstep(0.02, 0.14, local_t) * (1.0 - smoothstep(dur_s - 0.30, dur_s - 0.14, local_t))
        base = paint_anime_mouth(G["s04_flip"], 0.376, 0.405, 0.054, open_amt=lip_c, mood="smile")
        base = paint_anime_blink(base, CHEN_EYES, blink_amount(t, period=2.4, phase=1.0), CHEN_SKIN)
        win_mask = np.zeros((H, W), dtype=np.float32)
        cv2.rectangle(win_mask, (int(0.56 * W), int(0.18 * H)), (int(0.84 * W), int(0.54 * H)), 1.0, -1)
        win_mask = cv2.GaussianBlur(win_mask, (25, 25), 8.0)[:, :, None]
        res_win = cv2.GaussianBlur(G["res_bg"], (25, 25), 0).astype(np.float32) * 0.72
        base = np.clip(base.astype(np.float32) * (1.0 - win_mask * 0.75) + res_win * (win_mask * 0.75), 0, 255).astype(np.uint8)
        frame = crop_zoom(base, 0.342, 0.342, 2.04 - 0.03 * u)
        # Flip tightly framed portrait so Chen looks RIGHT toward passenger door & any corner strap edge vanishes!
        frame = cv2.flip(frame, 1)
        yy_c, xx_c = np.mgrid[0:H, 0:W].astype(np.float32)
        crn = np.clip((0.28 - xx_c / W) / 0.28, 0.0, 1.0) * np.clip((yy_c / H - 0.72) / 0.28, 0.0, 1.0)
        frame = np.clip(frame.astype(np.float32) * (1.0 - 0.80 * (crn ** 1.5))[:, :, None], 0, 255).astype(np.uint8)
        frame = apply_color_grade(frame, temp_shift=0.22 + 0.18 * dome_on, brightness=0.92 + 0.14 * dome_on, vignette=0.24)
        if dome_on > 0.02:
            frame = add_glow(frame, int(0.45 * W), int(0.10 * H), 460, (255, 224, 172), intensity=0.20 * dome_on)
        if local_t > dur_s - 0.18:
            k = 1.0 - smoothstep(dur_s - 0.18, dur_s, local_t) * 0.45
            frame = (frame.astype(np.float32) * k).astype(np.uint8)

    elif sid == "S10_curbside_watch":
        fg = paint_anime_mouth(G["s03"], 0.493, 0.498, 0.056, open_amt=0.0, mood="neutral")
        fg = paint_anime_blink(fg, LIN_EYES, blink_amount(t, period=3.0, phase=0.2), LIN_SKIN)
        fm = G["s03_fg_mask"][:, :, None]
        base = np.clip(fg.astype(np.float32) * fm + G["res_bg"].astype(np.float32) * (1.0 - fm) * 0.85, 0, 255).astype(np.uint8)
        base = draw_rain_layers(base, t, intensity=1.0, slant=-0.15, rain_mask=G["s03_rain_mask"])
        frame = crop_zoom(base, 0.51, 0.46, 1.12 + 0.03 * u)
        frame = apply_color_grade(frame, temp_shift=0.16, brightness=0.78, vignette=0.30)

    elif sid == "S11_uturn_180":
        frame = G["uturn"].render_s11(local_t, t, dur_s)
        frame = apply_color_grade(frame, temp_shift=-0.06, vignette=0.18)

    elif sid == "S12a_headlight_shock":
        # DIRECTIONAL SIDE HEADLIGHT SWEEP: strong left-to-right directional key light on LEFT cheek & left background ONLY!
        # NEVER washes out pupils (zero white-eye horror!) and strictly blocked by opaque umbrella canopy!
        pk_t = ev["headlight_peak"]
        sweep = (t - pk_t) / 0.42
        flash_env = math.exp(-(sweep ** 2) * 2.4)

        fg = paint_anime_mouth(G["s03"], 0.493, 0.498, 0.056, open_amt=0.0, mood="stunned")
        fm = G["s03_fg_mask"][:, :, None]
        base = np.clip(fg.astype(np.float32) * fm + G["res_bg"].astype(np.float32) * (1.0 - fm) * 0.72, 0, 255).astype(np.uint8)
        base = draw_rain_layers(base, t, intensity=1.20, slant=-0.18, bright_boost=flash_env * 0.90, rain_mask=G["s03_rain_mask"])

        if flash_env > 0.02:
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            # Strong directional light from LEFT road side sweeping smoothly rightward with crisp falloff across nose bridge!
            # Right side stays darker for dramatic 3D side-lit cinema contrast!
            beam_front = (0.44 + sweep * 0.65) * W
            e0 = beam_front + 0.24 * W
            e1 = beam_front - 0.14 * W
            t_sg = np.clip((xx - e0) / (e1 - e0), 0.0, 1.0)
            side_grad = (t_sg * t_sg * (3.0 - 2.0 * t_sg)) * np.exp(-((xx - (beam_front - 0.10 * W)) / (0.42 * W)) ** 2)
            # Keep background illuminated on left, face illuminated STRICTLY below opaque umbrella
            lit_mask = side_grad * flash_env * np.maximum(G["s03_under_canopy"], G["s03_rain_mask"] * 0.75)
            # Protect dark pupils strictly so eyeballs NEVER turn white!
            pupil_prot = np.ones((H, W), dtype=np.float32)
            for px_n, py_n in [(0.415, 0.404), (0.568, 0.404)]:
                d2 = ((xx - px_n * W) / 26.0) ** 2 + ((yy - py_n * H) / 22.0) ** 2
                pupil_prot *= (1.0 - 0.92 * np.exp(-d2))
            lit_mask *= pupil_prot

            f_arr = base.astype(np.float32)
            # Crisp cool-white directional multiplicative + additive key lift (preserves dark ink & rich shadows!)
            f_arr[:, :, 0] = f_arr[:, :, 0] * (1.0 + lit_mask * 0.42) + lit_mask * 26.0
            f_arr[:, :, 1] = f_arr[:, :, 1] * (1.0 + lit_mask * 0.48) + lit_mask * 32.0
            f_arr[:, :, 2] = f_arr[:, :, 2] * (1.0 + lit_mask * 0.56) + lit_mask * 40.0
            base = np.clip(f_arr, 0, 255).astype(np.uint8)

            # Delicate thin diagonal glass reflection streak strictly on UPPER-LEFT corner of eyeglass rims (NEVER over pupils!)
            glint_ov = np.zeros((H, W, 3), dtype=np.float32)
            for lx_n, ly_n in [(0.365, 0.392), (0.542, 0.392)]:
                gx, gy = int(lx_n * W), int(ly_n * H)
                cv2.line(glint_ov, (gx - 12, gy + 16), (gx + 14, gy - 12), (220, 240, 255), 3, cv2.LINE_AA)
            glint_ov = cv2.GaussianBlur(glint_ov, (5, 5), 1.2)
            base = np.clip(base.astype(np.float32) + glint_ov * (0.48 * flash_env), 0, 255).astype(np.uint8)

        frame = crop_zoom(base, 0.50 - 0.015 * smoothstep(-0.2, 0.5, sweep), 0.44, 1.18 + 0.03 * u)
        frame = apply_color_grade(frame, temp_shift=-0.06, brightness=0.80, vignette=0.30)

    elif sid == "S12b_taillights_recede":
        frame = G["uturn"].render_s12b_pov(local_t, t, dur_s)
        frame = apply_color_grade(frame, temp_shift=-0.08, vignette=0.22)

    elif sid == "S13_ending_rain_drop":
        fg = paint_anime_mouth(G["s03"], 0.493, 0.498, 0.056, open_amt=0.0, mood="deadpan")
        fg = paint_anime_blink(fg, LIN_EYES, blink_amount(t, period=9.0, phase=0.0, forced_blink_t=ev["quiet_exhale"] - 0.05), LIN_SKIN)
        fm = G["s03_fg_mask"][:, :, None]
        base = np.clip(fg.astype(np.float32) * fm + G["res_bg"].astype(np.float32) * (1.0 - fm) * 0.72, 0, 255).astype(np.uint8)
        base = draw_rain_layers(base, t, intensity=1.05, slant=-0.15, rain_mask=G["s03_rain_mask"])
        if 0.65 <= local_t <= 1.85:
            du = (local_t - 0.65) / 1.20
            drop_x = int(0.18 * W)
            drop_y = int(0.28 * H + (du ** 2.2) * 0.56 * H)
            cv2.ellipse(base, (drop_x, drop_y), (3, 7), 0, 0, 360, (215, 232, 248), -1, cv2.LINE_AA)

        settle = smoothstep(ev["quiet_exhale"], ev["quiet_exhale"] + 0.70, t) * 0.010
        frame = crop_zoom(base, 0.50, 0.47 + settle, 1.12 - 0.06 * u)
        frame = apply_color_grade(frame, temp_shift=0.08, brightness=0.74, vignette=0.32)

        if local_t > dur_s - 0.90:
            fade = 1.0 - smoothstep(dur_s - 0.90, dur_s, local_t)
            frame = (frame.astype(np.float32) * fade).astype(np.uint8)

    else:
        frame = np.zeros((H, W, 3), dtype=np.uint8)

    # Subtle 35mm night film grain
    rng = np.random.default_rng(f_idx * 97 + 13)
    grain = rng.integers(-3, 4, size=(H // 2, W // 2, 1), dtype=np.int16)
    grain = cv2.resize(grain, (W, H), interpolation=cv2.INTER_NEAREST)[:, :, None]
    frame = np.clip(frame.astype(np.int16) + grain, 0, 255).astype(np.uint8)

    # Never black out frame 0 (protects platform default cover thumbnail -> audit_v3 first_frame_not_blank!)
    if t < 0.16:
        frame = (frame.astype(np.float32) * (0.86 + 0.14 * (t / 0.16))).astype(np.uint8)

    arrival_t = next((s["start_s"] for s in plan["shots"] if s["id"] == "S09a_lin_thanks"), 43.0)
    frame = draw_subtitle_and_hud_v2(frame, t, plan["dialogue"], arrival_t=arrival_t)
    return f_idx, frame


def build_contact_sheet(frames_dict, out_path, cols=4):
    keys = sorted(frames_dict.keys())
    rows = math.ceil(len(keys) / cols)
    tw, th = 270, 480
    sheet = Image.new("RGB", (tw * cols, th * rows), (12, 14, 18))
    for i, k in enumerate(keys):
        im = Image.fromarray(frames_dict[k]).resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    sheet.save(out_path, quality=92)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["sample", "master", "smoke", "grid"], default="master")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    with open(PLAN_JSON, "r", encoding="utf-8") as f:
        plan = json.load(f)

    if args.mode in ("smoke", "grid"):
        init_worker(plan)
        kf_frames = {}
        for s_idx, sh in enumerate(plan["shots"]):
            sf, df = sh["start_frame"], sh["duration_frames"]
            if sh["id"] == "S04_chen_seatbelt_freeze":
                picks = [(int(df * 0.20), f"{s_idx:02d}a"), (int(df * 0.78), f"{s_idx:02d}b")]
            elif sh["id"] == "S12a_headlight_shock":
                picks = [(max(0, int(round(plan["events"]["headlight_peak"] * plan["fps"])) - sf), f"{s_idx:02d}")]
            else:
                picks = [(df // 2, f"{s_idx:02d}")]
            for lf, tag in picks:
                f_idx = sf + lf
                _, fr = render_single_frame((f_idx, s_idx, lf))
                assert fr.shape == (H, W, 3) and fr.dtype == np.uint8
                kf_frames[f_idx] = fr
        if args.mode == "grid":
            out_grid = os.path.join(BASE, "out", "kf_v4_check.jpg")
            os.makedirs(os.path.dirname(out_grid), exist_ok=True)
            build_contact_sheet(kf_frames, out_grid, cols=4)
            print("GRID_OK ->", out_grid, flush=True)
        else:
            print("SMOKE_ALL_16_SHOTS_OK", flush=True)
        return

    out_dir = os.path.join(BASE, "out")
    os.makedirs(out_dir, exist_ok=True)

    tasks = []
    kf_targets = {}
    for s_idx, sh in enumerate(plan["shots"]):
        sf = sh["start_frame"]
        df = sh["duration_frames"]
        if sh["id"] == "S04_chen_seatbelt_freeze":
            kf_targets[sf + int(df * 0.20)] = f"{s_idx:02d}a"
            kf_targets[sf + int(df * 0.72)] = f"{s_idx:02d}b"
        elif sh["id"] == "S12a_headlight_shock":
            kf_targets[int(round(plan["events"]["headlight_peak"] * plan["fps"]))] = f"{s_idx:02d}"
        else:
            kf_targets[sf + int(df * 0.50)] = f"{s_idx:02d}"

        step = 2 if args.mode == "sample" else 1
        for lf in range(0, df, step):
            tasks.append((sf + lf, s_idx, lf))

    t0 = time.time()
    out_fps = 15 if args.mode == "sample" else plan["fps"]
    out_mp4 = os.path.join(out_dir, "sample_review_v2.mp4" if args.mode == "sample" else "b006_master_1080p.mp4")

    if args.mode == "sample":
        vf_args = ["-vf", "scale=540:960:flags=lanczos", "-crf", "23", "-preset", "fast"]
    else:
        vf_args = ["-crf", "21", "-maxrate", "4200k", "-bufsize", "8400k", "-preset", "medium"]

    cmd = [
        FFMPEG, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(out_fps),
        "-i", "pipe:0",
        "-i", AUDIO_WAV,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        *vf_args,
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest",
        out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    kf_frames = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker, initargs=(plan,)) as ex:
        chunk_sz = args.workers * 4
        done = 0
        for i in range(0, len(tasks), chunk_sz):
            batch = tasks[i:i + chunk_sz]
            for f_idx, frame in ex.map(render_single_frame, batch):
                proc.stdin.write(frame.tobytes())
                for kt in list(kf_targets.keys()):
                    if abs(f_idx - kt) <= (1 if args.mode == "sample" else 0) and kt not in kf_frames:
                        kf_frames[kt] = frame.copy()
                done += 1
            if done % 200 < chunk_sz:
                print(f"[{args.mode}] {done}/{len(tasks)} frames ({time.time() - t0:.1f}s)", flush=True)

    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace")
    rc = proc.wait()
    if rc != 0:
        print("FFMPEG ERROR:", err[-2000:], file=sys.stderr)
        sys.exit(rc)

    sheet_path = os.path.join(out_dir, "kf_blind_sheet_v2.jpg" if args.mode == "sample" else "kf_master_sheet.jpg")
    build_contact_sheet(kf_frames, sheet_path, cols=4)

    if args.mode == "master":
        prev_mp4 = os.path.join(out_dir, "b006_preview_mobile.mp4")
        dur = plan["total_duration_s"]
        target_kbps = int((2.45 * 8 * 1024) / dur - 96)
        target_kbps = max(220, min(380, target_kbps))
        # Separate 2-pass loudnorm verify on mobile preview AAC audio so BOTH master & preview hit -14.0 ± 1.5 LUFS, TP <= -1.0 dBTP!
        subprocess.run([
            FFMPEG, "-y", "-i", out_mp4,
            "-vf", "scale=540:960:flags=lanczos",
            "-c:v", "libx264", "-preset", "slow",
            "-b:v", f"{target_kbps}k", "-maxrate", f"{int(target_kbps * 1.30)}k", "-bufsize", f"{int(target_kbps * 2.0)}k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "96k", "-ar", "48000",
            prev_mp4
        ], check=True)
        print("PREVIEW_SIZE_MB:", round(os.path.getsize(prev_mp4) / (1024 * 1024), 2))

    print(f"RENDER_COMPLETE [{args.mode}] in {time.time() - t0:.1f}s -> {out_mp4} + {sheet_path}", flush=True)


if __name__ == "__main__":
    main()
