import os
import sys
import math
import time
import argparse
import subprocess
import numpy as np
import torch
import torch.nn.functional as F
from scipy.special import jv, jn_zeros
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ==============================================================================
# B003: LIQUID GOLD CYMATICS — GPU CUDA Optical Physics Cinema Renderer
# 1080x1920 Vertical 9:16 | 120.0 BPM | 24.0s
# ==============================================================================

W, H = 1080, 1920
DURATION = 24.0
BPM = 120.0
BEAT_SEC = 60.0 / BPM  # 0.500s

# Timeline Events (Exact Beat-Locked Choreography)
# Act 1: 0.00 - 4.00  | 174 Hz · 混沌未明 (Turbulent Gold Nebula, 24° tilt)
# Act 2: 4.00 - 8.00  | 432 Hz · 六芒共振 (Snap into 6-fold Lotus, rise to 6° God's-eye)
# Act 3: 8.00 - 12.00 | 528 Hz · 星穹跃迁 (3D Z-launch burst -> 44° Macro DOF -> 8-fold Rose)
# Act 4: 12.00 - 13.00| 639 Hz · 五芒结界 (Fast beat jump -> 5-fold Star)
# Act 4b:13.00 - 14.00| 741 Hz · 十重星环 (Fast beat jump -> 10-fold Cathedral Ring)
# Act 4c:14.00 - 15.40| 852 Hz · 圣殿迷宫 (Fast beat jump -> 7/14-fold Sacred Web)
# Act 5: 15.40 - 16.00| 0.60s Vacuum Breath-Hold (Singularity Orb levitation + "当频率对了")
# Act 6: 16.00 - 24.00| 963 Hz · 万象归频 (12-fold Golden Cathedral + God Rays + Finale Couplet)

EVENTS = [
    (0.00,  174, "混沌未明", 0),
    (4.00,  432, "六芒共振", 1),
    (8.00,  528, "星穹跃迁", 2),
    (12.00, 639, "五芒结界", 3),
    (13.00, 741, "十重星环", 4),
    (14.00, 852, "圣殿迷宫", 5),
    (15.40, 963, "",         6),  # breath-hold singularity
    (16.00, 963, "终极星穹", 7),
]

SHOCK_TIMES = [4.00, 8.00, 12.00, 13.00, 14.00, 16.00, 18.00, 20.00]


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def lerp(a, b, t):
    return a + (b - a) * t


def build_bessel_lut(device, max_order=14, max_x=42.0, n_pts=4096):
    xs = np.linspace(0.0, max_x, n_pts, dtype=np.float32)
    lut = np.zeros((max_order + 1, n_pts), dtype=np.float32)
    for n in range(max_order + 1):
        lut[n] = jv(n, xs).astype(np.float32)
    zeros = {}
    for n in range(max_order + 1):
        zeros[n] = jn_zeros(n, 9).astype(np.float32)
    return torch.from_numpy(lut).to(device), zeros, max_x, n_pts


def sample_bessel(lut, max_x, n_pts, order, x):
    # Linear interpolation on GPU
    idx_f = torch.clamp(x * ((n_pts - 1) / max_x), 0.0, n_pts - 1.001)
    idx0 = idx_f.long()
    frac = idx_f - idx0.float()
    row = lut[order]
    return row[idx0] * (1.0 - frac) + row[idx0 + 1] * frac


def eval_chladni_mode(lut, zeros, max_x, n_pts, mode_id, x, y, phase=0.0):
    r = torch.sqrt(x * x + y * y + 1e-8)
    th = torch.atan2(y, x) + phase

    if mode_id == 0:
        # Weak drifting interference waves (chaos stage)
        val = (
            0.5 * sample_bessel(lut, max_x, n_pts, 2, zeros[2][2] * r) * torch.cos(2 * th)
            + 0.5 * sample_bessel(lut, max_x, n_pts, 3, zeros[3][1] * r) * torch.sin(3 * th)
        )
        return val
    elif mode_id == 1:
        # 432 Hz: Crisp 6-fold Sacred Lotus Resonance
        j3 = sample_bessel(lut, max_x, n_pts, 3, zeros[3][2] * r) * torch.cos(3 * th)
        j6 = sample_bessel(lut, max_x, n_pts, 6, zeros[6][1] * r) * torch.cos(6 * th)
        j0 = sample_bessel(lut, max_x, n_pts, 0, zeros[0][3] * r)
        return j3 + 0.55 * j6 + 0.25 * j0
    elif mode_id == 2:
        # 528 Hz: 8-fold Celestial Rose Mandala
        j4 = sample_bessel(lut, max_x, n_pts, 4, zeros[4][3] * r) * torch.cos(4 * th)
        j8 = sample_bessel(lut, max_x, n_pts, 8, zeros[8][2] * r) * torch.cos(8 * th)
        return j4 - 0.65 * j8
    elif mode_id == 3:
        # 639 Hz: 5-fold Star Pentagram Sanctuary
        j5 = sample_bessel(lut, max_x, n_pts, 5, zeros[5][3] * r) * torch.cos(5 * th)
        j0 = sample_bessel(lut, max_x, n_pts, 0, zeros[0][4] * r)
        return j5 + 0.48 * j0
    elif mode_id == 4:
        # 741 Hz: 10-fold Harmonic Crown
        j5 = sample_bessel(lut, max_x, n_pts, 5, zeros[5][4] * r) * torch.cos(5 * th)
        j10 = sample_bessel(lut, max_x, n_pts, 10, zeros[10][2] * r) * torch.cos(10 * th)
        return j5 - 0.72 * j10
    elif mode_id == 5:
        # 852 Hz: 7/14-fold Sacred Interference Labyrinth
        j7 = sample_bessel(lut, max_x, n_pts, 7, zeros[7][3] * r) * torch.cos(7 * th)
        j14 = sample_bessel(lut, max_x, n_pts, 14, zeros[14][1] * r) * torch.cos(14 * th)
        return j7 + 0.58 * j14
    elif mode_id == 7:
        # 963 Hz: Ultimate 12-fold Golden Cathedral Mandala
        j6 = sample_bessel(lut, max_x, n_pts, 6, zeros[6][4] * r) * torch.cos(6 * th)
        j12 = sample_bessel(lut, max_x, n_pts, 12, zeros[12][3] * r) * torch.cos(12 * th)
        j0 = sample_bessel(lut, max_x, n_pts, 0, zeros[0][5] * r)
        return 0.78 * j6 + 0.70 * j12 + 0.34 * j0
    else:
        return torch.zeros_like(r)


def get_camera(t):
    """Returns (tilt_deg, azim_rad, cam_dist, focal_dist, cy_frac)"""
    # Pull back generously so disc NEVER collides with top header or bottom couplet,
    # while keeping 42° Macro Act 3 intimately dramatic!
    if t < 4.0:
        u = ease_in_out_cubic(t / 4.0)
        tilt = lerp(24.0, 16.0, u)
        dist = lerp(3.60, 3.42, u)
        azim = 0.25 * t
        cy_f = 0.455
    elif t < 8.0:
        # Rise smoothly to majestic near-top-down God's-eye view to showcase 6-fold symmetry
        u = ease_in_out_cubic((t - 4.0) / 2.2)
        tilt = lerp(16.0, 4.0, u)
        dist = lerp(3.42, 3.36, u)
        azim = 1.0 + 0.14 * (t - 4.0)
        cy_f = 0.455
    elif t < 12.0:
        # Dramatic swoop down to 44° Macro 3D perspective with shallow DOF!
        u1 = ease_out_cubic(min(1.0, (t - 8.0) / 1.4))
        u2 = ease_in_out_cubic(max(0.0, (t - 9.4) / 2.6))
        tilt = lerp(4.0, 44.0, u1) - 6.0 * u2
        dist = lerp(3.36, 2.75, u1) + 0.22 * u2
        azim = 1.56 + 0.30 * (t - 8.0)
        cy_f = lerp(0.455, 0.485, u1)
    elif t < 15.4:
        # Rising rapid-fire ascent back to dramatic 14° heroic overview
        u = ease_in_out_cubic((t - 12.0) / 3.4)
        tilt = lerp(38.0, 12.0, u)
        dist = lerp(2.97, 3.38, u)
        azim = 2.76 + 0.42 * (t - 12.0)
        cy_f = lerp(0.485, 0.455, u)
    elif t < 16.0:
        # Breath-hold intimate zoom onto glowing levitating singularity orb
        u = ease_in_out_cubic((t - 15.4) / 0.6)
        tilt = lerp(12.0, 26.0, u)
        dist = lerp(3.38, 3.12, u)
        azim = 4.19 + 0.12 * (t - 15.4)
        cy_f = 0.455
    else:
        # 16.0 - 24.0: Explosive pull-back into regal museum cathedral panorama
        u = ease_out_cubic(min(1.0, (t - 16.0) / 2.6))
        u_slow = (t - 16.0) / 8.0
        tilt = lerp(26.0, 8.0, u) - 3.0 * u_slow
        dist = lerp(3.12, 3.56, u) + 0.12 * u_slow
        azim = 4.26 + 0.10 * (t - 16.0)
        cy_f = lerp(0.455, 0.440, u)  # generous pure dark negative space below disc for finale couplet!

    return tilt, azim, dist, dist, cy_f


def get_camera_basis(tilt_deg, azim_rad, cam_dist, device):
    tilt = math.radians(tilt_deg)
    # Camera orbits in XZ/YZ around origin looking at (0, 0, 0.02)
    target = torch.tensor([0.0, 0.0, 0.02], device=device, dtype=torch.float32)
    cx = cam_dist * math.sin(tilt) * math.sin(azim_rad)
    cy = -cam_dist * math.sin(tilt) * math.cos(azim_rad)
    cz = cam_dist * math.cos(tilt) + 0.02
    cam_pos = torch.tensor([cx, cy, cz], device=device, dtype=torch.float32)

    fwd = F.normalize(target - cam_pos, dim=0)
    # Use rotated world up so near-top-down doesn't gimbal-lock
    ref_up = torch.tensor([-math.sin(azim_rad), math.cos(azim_rad), 0.0], device=device, dtype=torch.float32)
    right = F.normalize(torch.linalg.cross(fwd, ref_up), dim=0)
    up = F.normalize(torch.linalg.cross(right, fwd), dim=0)
    return cam_pos, right, up, fwd


def make_gaussian_kernel_1d(sigma, device):
    radius = max(1, int(math.ceil(sigma * 3.0)))
    xs = torch.arange(-radius, radius + 1, device=device, dtype=torch.float32)
    k = torch.exp(-0.5 * (xs / sigma) ** 2)
    k = k / k.sum()
    return k


def sep_blur(img_bchw, sigma, device):
    if sigma < 0.4:
        return img_bchw
    k = make_gaussian_kernel_1d(sigma, device)
    c = img_bchw.shape[1]
    pad = k.shape[0] // 2
    kx = k.view(1, 1, 1, -1).expand(c, 1, 1, -1)
    ky = k.view(1, 1, -1, 1).expand(c, 1, -1, 1)
    out = F.conv2d(img_bchw, kx, padding=(0, pad), groups=c)
    out = F.conv2d(out, ky, padding=(pad, 0), groups=c)
    return out


def anamorphic_streak(img_bchw, sigma_x, sigma_y, device):
    c = img_bchw.shape[1]
    kx = make_gaussian_kernel_1d(sigma_x, device)
    ky = make_gaussian_kernel_1d(sigma_y, device)
    px = kx.shape[0] // 2
    py = ky.shape[0] // 2
    out = F.conv2d(img_bchw, kx.view(1, 1, 1, -1).expand(c, 1, 1, -1), padding=(0, px), groups=c)
    out = F.conv2d(out, ky.view(1, 1, -1, 1).expand(c, 1, -1, 1), padding=(py, 0), groups=c)
    return out


def radial_god_rays(img_bchw, cx_norm, cy_norm, strength, device, steps=30):
    """Fast GPU volumetric radial light shafts from disc center (ultra-smooth 30-step)."""
    if strength <= 1e-4:
        return torch.zeros_like(img_bchw)
    B, C, h, w = img_bchw.shape
    ys = torch.linspace(-1.0, 1.0, h, device=device)
    xs = torch.linspace(-1.0, 1.0, w, device=device)
    gy, gx = torch.meshgrid(ys, xs, indexing='ij')
    cx = cx_norm * 2.0 - 1.0
    cy = cy_norm * 2.0 - 1.0
    dx = gx - cx
    dy = gy - cy

    acc = torch.zeros_like(img_bchw)
    decay = 0.935
    weight = 1.0
    for i in range(1, steps + 1):
        scale = 1.0 - (i / float(steps)) * 0.44
        sx = cx + dx * scale
        sy = cy + dy * scale
        grid = torch.stack([sx, sy], dim=-1).unsqueeze(0)
        sample = F.grid_sample(img_bchw, grid, mode='bilinear', padding_mode='zeros', align_corners=False)
        acc = acc + sample * weight
        weight *= decay
    acc = acc * (strength / steps)
    return acc


def aces_filmic(x):
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return torch.clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)


def splat_particles_bilinear(buf_chw, u, v, color_nc3, weight_n, H_buf, W_buf):
    """Antialiased subpixel 2x2 bilinear scatter_add onto HDR canvas."""
    valid = (u >= 1.0) & (u < W_buf - 2.0) & (v >= 1.0) & (v < H_buf - 2.0) & (weight_n > 1e-4)
    if not valid.any():
        return
    u = u[valid]
    v = v[valid]
    col = color_nc3[valid] * weight_n[valid].unsqueeze(1)  # (M, 3)

    x0 = torch.floor(u).long()
    y0 = torch.floor(v).long()
    fx = (u - x0.float()).unsqueeze(1)
    fy = (v - y0.float()).unsqueeze(1)

    flat = buf_chw.view(3, -1)
    for ox, wx in ((0, 1.0 - fx), (1, fx)):
        for oy, wy in ((0, 1.0 - fy), (1, fy)):
            idx = (y0 + oy) * W_buf + (x0 + ox)
            w = wx * wy
            for ch in range(3):
                flat[ch].scatter_add_(0, idx, (col[:, ch:ch+1] * w).squeeze(1))


class TypographyOverlay:
    """Museum-grade anti-aliased Serif + Hairline HUD rendered cleanly via PIL."""

    def __init__(self):
        # Discover fonts on Windows or Linux
        serif_candidates = [
            r"C:\Windows\Fonts\NotoSerifSC-VF.ttf",
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Medium.ttc",
            r"C:\Windows\Fonts\simsun.ttc",
        ]
        sans_candidates = [
            r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            r"C:\Windows\Fonts\msyhl.ttc",
        ]
        self.serif_path = next((p for p in serif_candidates if os.path.exists(p)), None)
        self.sans_path = next((p for p in sans_candidates if os.path.exists(p)), None)
        print(f"[Font] serif={self.serif_path} sans={self.sans_path}", flush=True)

        self.f_micro = self._load_font(self.sans_path, 22, weight=400)
        self.f_hz = self._load_font(self.serif_path, 92, weight=500)
        self.f_unit = self._load_font(self.sans_path, 30, weight=400)
        self.f_state = self._load_font(self.serif_path, 36, weight=500)
        self.f_whisper = self._load_font(self.serif_path, 54, weight=500)
        self.f_couplet_1 = self._load_font(self.serif_path, 50, weight=400)
        self.f_couplet_2 = self._load_font(self.serif_path, 58, weight=600)

    def _load_font(self, path, size, weight=None):
        if path is None:
            return ImageFont.load_default()
        font = ImageFont.truetype(path, size)
        if weight is not None and "VF" in os.path.basename(path):
            try:
                font.set_variation_by_axes([weight])
            except Exception:
                pass
        return font

    def _draw_tracked_center(self, draw, y, text, font, fill, tracking=0, cx=W // 2):
        # Measure character widths for refined luxury letter-spacing
        widths = [draw.textbbox((0, 0), ch, font=font)[2] for ch in text]
        total_w = sum(widths) + tracking * max(0, len(text) - 1)
        x = cx - total_w / 2.0
        for ch, cw in zip(text, widths):
            draw.text((x, y), ch, font=font, fill=fill)
            x += cw + tracking

        self._cache_key = None
        self._cache_gpu = None

    def render_overlay_gpu(self, t, freq_display, state_label, device):
        """Cached, crop-blurred RGBA overlay transferred to GPU only when text/alpha changes!"""
        header_alpha = 1.0
        if 15.35 <= t <= 16.05:
            header_alpha = 0.22 + 0.78 * (1.0 - smoothstep(15.35, 15.55, t) * (1.0 - smoothstep(15.95, 16.05, t)))
        a_hdr = int(round(255 * header_alpha))

        wa = 0
        if 15.40 <= t <= 16.12:
            w_in = smoothstep(15.40, 15.60, t)
            w_out = 1.0 - smoothstep(15.96, 16.12, t)
            wa = int(round(255 * w_in * w_out))

        la1 = int(round(255 * smoothstep(18.4, 19.3, t))) if t >= 18.4 else 0
        la2 = int(round(255 * smoothstep(19.6, 20.6, t))) if t >= 18.4 else 0
        hz_int = int(round(freq_display))

        # Quantize smooth fades to 2-step alpha precision (invisible visually, 95%+ cache hit!)
        key = (hz_int, state_label, a_hdr // 2, wa // 2, la1 // 2, la2 // 2)
        if key == self._cache_key and self._cache_gpu is not None:
            return self._cache_gpu

        # Render only top strip (0..380) and bottom strip (1300..1540) to avoid blurring 2M empty pixels!
        def render_strip(h_strip, y_off, draw_fn):
            lay = Image.new("RGBA", (W, h_strip), (0, 0, 0, 0))
            shd = Image.new("RGBA", (W, h_strip), (0, 0, 0, 0))
            draw_fn(ImageDraw.Draw(lay), ImageDraw.Draw(shd), y_off)
            shd = shd.filter(ImageFilter.GaussianBlur(radius=7))
            return Image.alpha_composite(shd, lay)

        def draw_top(d, ds, yo):
            micro_txt = "CHLADNI  RESONANCE  //  ACOUSTIC FIELD"
            self._draw_tracked_center(d, 130 - yo, micro_txt, self.f_micro, (216, 186, 132, int(a_hdr * 0.78)), tracking=5)
            hz_num = str(hz_int)
            nb = d.textbbox((0, 0), hz_num, font=self.f_hz)
            ub = d.textbbox((0, 0), " Hz", font=self.f_unit)
            nw = nb[2] - nb[0]
            uw = ub[2] - ub[0]
            x_start = (W - (nw + uw + 6)) / 2.0
            y_hz = 166 - yo
            ds.text((x_start, y_hz + 2), hz_num, font=self.f_hz, fill=(0, 0, 0, int(a_hdr * 0.80)))
            ds.text((x_start + nw + 6, y_hz + 52), " Hz", font=self.f_unit, fill=(0, 0, 0, int(a_hdr * 0.70)))
            d.text((x_start, y_hz), hz_num, font=self.f_hz, fill=(252, 242, 218, int(a_hdr * 0.98)))
            d.text((x_start + nw + 6, y_hz + 52), " Hz", font=self.f_unit, fill=(228, 192, 124, int(a_hdr * 0.90)))
            line_w = 190
            y_line = 274 - yo
            d.line([(W // 2 - line_w // 2, y_line), (W // 2 + line_w // 2, y_line)], fill=(224, 188, 122, int(a_hdr * 0.48)), width=1)
            if state_label:
                self._draw_tracked_center(ds, y_line + 18, state_label, self.f_state, (0, 0, 0, int(a_hdr * 0.65)), tracking=14)
                self._draw_tracked_center(d, y_line + 16, state_label, self.f_state, (242, 222, 182, int(a_hdr * 0.92)), tracking=14)

        top_img = render_strip(380, 0, draw_top)
        top_np = np.array(top_img, dtype=np.float32) / 255.0
        top_t = torch.from_numpy(top_np).to(device).permute(2, 0, 1)  # (4, 380, W)

        bot_t = None
        if wa > 2 or la1 > 2 or la2 > 2:
            def draw_bot(d, ds, yo):
                if wa > 2:
                    txt = "当频率对了"
                    self._draw_tracked_center(ds, 1384 - yo, txt, self.f_whisper, (0, 0, 0, int(wa * 0.85)), tracking=16)
                    self._draw_tracked_center(d, 1382 - yo, txt, self.f_whisper, (255, 246, 224, wa), tracking=16)
                if la1 > 2:
                    d.line([(W // 2 - 42, 1336 - yo), (W // 2 + 42, 1336 - yo)], fill=(232, 194, 122, int(la1 * 0.72)), width=2)
                    c1 = "不是世界太混乱"
                    self._draw_tracked_center(ds, 1362 - yo, c1, self.f_couplet_1, (0, 0, 0, int(la1 * 0.90)), tracking=12)
                    self._draw_tracked_center(d, 1360 - yo, c1, self.f_couplet_1, (242, 230, 206, int(la1 * 0.96)), tracking=12)
                if la2 > 2:
                    c2 = "是你还没调对频率"
                    self._draw_tracked_center(ds, 1438 - yo, c2, self.f_couplet_2, (0, 0, 0, int(la2 * 0.92)), tracking=12)
                    self._draw_tracked_center(d, 1436 - yo, c2, self.f_couplet_2, (255, 244, 212, la2), tracking=12)

            bot_img = render_strip(250, 1300, draw_bot)
            bot_np = np.array(bot_img, dtype=np.float32) / 255.0
            bot_t = torch.from_numpy(bot_np).to(device).permute(2, 0, 1)  # (4, 250, W)

        self._cache_key = key
        self._cache_gpu = (top_t, bot_t)
        return self._cache_gpu


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fps", type=int, default=60)
    parser.add_argument("--particles", type=int, default=90000)
    parser.add_argument("--embers", type=int, default=12000)
    parser.add_argument("--keyframes-only", action="store_true")
    parser.add_argument("--out-dir", type=str, required=True)
    parser.add_argument("--ffmpeg", type=str, default="ffmpeg")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[B003 CUDA] device={device} ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'}) fps={args.fps} N={args.particles}+{args.embers}", flush=True)

    torch.manual_seed(20261217)
    np.random.seed(20261217)

    lut, zeros, max_x, n_pts = build_bessel_lut(device)
    typo = TypographyOverlay()

    # Precompute pixel normalized grids for 3D ray-plane intersection
    # Compute disc background at full 1080x1920 on GPU
    py_grid = torch.arange(H, device=device, dtype=torch.float32)
    px_grid = torch.arange(W, device=device, dtype=torch.float32)
    gy, gx = torch.meshgrid(py_grid, px_grid, indexing='ij')  # (H, W)
    # Vignette base (centered at 0.5, 0.47)
    vx_n = (gx / W - 0.5) * 1.15
    vy_n = (gy / H - 0.47) * 1.65
    bg_radial = torch.exp(-(vx_n * vx_n + vy_n * vy_n) * 1.35)
    # Deep Velvet Leica Obsidian Gallery Backdrop (rich dark contrast so 24K liquid gold POPS!)
    bg_base = torch.stack([
        0.0022 + 0.0095 * bg_radial,
        0.0026 + 0.0105 * bg_radial,
        0.0045 + 0.0155 * bg_radial,
    ], dim=0)  # (3, H, W)

    # Initialize 90,000 primary acoustic gold particles uniformly inside circular plate r <= 0.96
    N = args.particles
    rad0 = torch.sqrt(torch.rand(N, device=device)) * 0.955
    ang0 = torch.rand(N, device=device) * (2.0 * math.pi)
    px = rad0 * torch.cos(ang0)
    py = rad0 * torch.sin(ang0)
    pz = torch.rand(N, device=device) * 0.04
    vx = -torch.sin(ang0) * 0.25
    vy = torch.cos(ang0) * 0.25
    vz = torch.zeros(N, device=device)

    # Pre-warm Act 1 swirling golden vortex for 2.0s so FRAME 0 opens immediately on dramatic liquid-gold nebula!
    for w_i in range(80):
        wt = -2.0 + w_i * 0.025
        wsdt = 0.025
        r_w = torch.sqrt(px * px + py * py + 1e-6)
        ang_w = torch.atan2(py, px)
        fx_w = -torch.sin(ang_w) * (0.65 + 0.45 * torch.sin(3.0 * r_w - wt * 2.2)) + 0.55 * torch.sin(py * 5.2 + wt * 2.4) - px * (0.42 * (r_w - 0.52))
        fy_w =  torch.cos(ang_w) * (0.65 + 0.45 * torch.sin(3.0 * r_w - wt * 2.2)) + 0.55 * torch.cos(px * 5.2 - wt * 2.1) - py * (0.42 * (r_w - 0.52))
        vx = (vx + fx_w * wsdt) * (1.0 - 2.2 * wsdt)
        vy = (vy + fy_w * wsdt) * (1.0 - 2.2 * wsdt)
        px = px + vx * wsdt
        py = py + vy * wsdt
        r_w2 = torch.sqrt(px * px + py * py + 1e-8)
        out_w = r_w2 > 0.96
        if out_w.any():
            px = torch.where(out_w, (px / r_w2) * 0.96, px)
            py = torch.where(out_w, (py / r_w2) * 0.96, py)

    # Per-particle visual traits (rich 24K molten amber-gold to champagne ivory)
    p_bright = 0.58 + 0.95 * (torch.rand(N, device=device) ** 1.55)
    p_hue = torch.rand(N, device=device)  # 0=rich 24K molten amber-gold, 1=bright champagne pearl
    p_base_col = torch.stack([
        1.00 + 0.04 * p_hue,
        0.58 + 0.30 * p_hue,
        0.10 + 0.38 * p_hue,
    ], dim=1)  # (N, 3)

    # Initialize 12,000 Ascension Embers (rise in 3D space during climax!)
    NE = args.embers
    erad = torch.sqrt(torch.rand(NE, device=device)) * 0.94
    eang = torch.rand(NE, device=device) * (2.0 * math.pi)
    ex = erad * torch.cos(eang)
    ey = erad * torch.sin(eang)
    ez = torch.rand(NE, device=device) * 0.65
    evz = 0.06 + 0.14 * torch.rand(NE, device=device)
    ephase = torch.rand(NE, device=device) * 6.28318
    e_bright = 0.40 + 0.85 * torch.rand(NE, device=device)

    # Exponential motion-trail HDR buffer (3, H, W)
    trail_buf = torch.zeros((3, H, W), device=device, dtype=torch.float32)

    # Keyframe timestamps for Gate 2 9-grid visual audit
    kf_times = [0.20, 3.60, 5.20, 8.25, 10.60, 12.60, 14.70, 15.75, 21.50]
    kf_frames = {int(round(t * args.fps)): t for t in kf_times}
    kf_saved = []

    total_frames = int(round(DURATION * args.fps))
    dt = 1.0 / args.fps
    substeps = 2 if args.fps >= 60 else 4
    sdt = dt / substeps

    # FFmpeg video writer (only if not keyframes-only)
    proc = None
    out_mp4 = os.path.join(args.out_dir, "b003_video_only.mp4")
    if not args.keyframes_only:
        cmd = [
            args.ffmpeg, "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(args.fps),
            "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            out_mp4
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    # Helper to find active event
    def get_active_event(t):
        cur = EVENTS[0]
        for ev in EVENTS:
            if t >= ev[0]:
                cur = ev
        return cur

    # Smooth frequency readout state
    freq_smooth = 174.0
    prev_mode = 0
    focal_len_px = 1420.0  # 50mm cinema prime aesthetic on 1080px width
    t_start_wall = time.time()

    for fidx in range(total_frames):
        t = fidx * dt
        ev_t, target_freq, state_label, mode_id = get_active_event(t)
        t_since_ev = t - ev_t

        # Smooth frequency readout glide
        freq_smooth += (target_freq - freq_smooth) * min(1.0, dt * 9.5)

        # ---- DETECT MODE TRANSITION IMPULSES ----
        just_switched = (mode_id != prev_mode)
        if just_switched:
            if mode_id == 1:
                # Subtle crisp acoustic pop to shake loose chaos into 6-fold lotus
                vz = vz + (0.45 + 0.55 * torch.rand(N, device=device))
                vx = vx * 0.45
                vy = vy * 0.45
            elif mode_id == 2:
                # HUGE 3D Beat-Drop Z-Launch! Particles leap into 3D mid-air for macro shot!
                r_now = torch.sqrt(px * px + py * py + 1e-6)
                vz = vz + (1.35 + 1.15 * torch.rand(N, device=device)) * (1.15 - 0.35 * r_now)
                vx = vx + (px / r_now) * 0.35 + torch.randn(N, device=device) * 0.35
                vy = vy + (py / r_now) * 0.35 + torch.randn(N, device=device) * 0.35
            elif mode_id in (3, 4, 5):
                # Crisp beat-locked acoustic hop!
                vz = vz + (0.65 + 0.65 * torch.rand(N, device=device))
                vx = vx + torch.randn(N, device=device) * 0.28
                vy = vy + torch.randn(N, device=device) * 0.28
            elif mode_id == 6:
                # Breath-hold singularity pull!
                vz = vz + 0.55
            elif mode_id == 7:
                # ULTIMATE 963 Hz EXPLOSION FROM SINGULARITY ORB!
                ang_exp = torch.atan2(py, px) + torch.randn(N, device=device) * 0.25
                spd_exp = 1.4 + 2.8 * torch.rand(N, device=device)
                vx = torch.cos(ang_exp) * spd_exp
                vy = torch.sin(ang_exp) * spd_exp
                vz = 0.8 + 1.4 * torch.rand(N, device=device)
                # Reset ascension embers near disc for dramatic upward drift
                ez = torch.rand(NE, device=device) * 0.12
            prev_mode = mode_id

        # ---- PHYSICS SUBSTEPS ON GPU ----
        eps_g = 0.008
        for _ in range(substeps):
            if mode_id == 0:
                # Act 1: Swirling luminous golden cosmos chaos with subtle acoustic trembling
                r = torch.sqrt(px * px + py * py + 1e-6)
                ang = torch.atan2(py, px)
                # Curl-like swirling vortices
                fx_c = -torch.sin(ang) * (0.65 + 0.45 * torch.sin(3.0 * r - t * 2.2)) + 0.55 * torch.sin(py * 5.2 + t * 2.4)
                fy_c =  torch.cos(ang) * (0.65 + 0.45 * torch.sin(3.0 * r - t * 2.2)) + 0.55 * torch.cos(px * 5.2 - t * 2.1)
                # Gentle radial breathing
                fx_c = fx_c - px * (0.42 * (r - 0.52))
                fy_c = fy_c - py * (0.42 * (r - 0.52))
                vx = (vx + fx_c * sdt) * (1.0 - 2.2 * sdt)
                vy = (vy + fy_c * sdt) * (1.0 - 2.2 * sdt)
                # Floating micro-bounce in Z
                target_z = 0.025 + 0.035 * torch.sin(r * 9.0 - t * 5.0 + ang * 2.0) ** 2
                vz = (vz + (target_z - pz) * 18.0 * sdt) * (1.0 - 4.5 * sdt)
            elif mode_id == 6:
                # Act 5: 0.60s Vacuum Breath-Hold -> Implode into floating luminous 3D orb at (0,0,0.20)
                # Tiny spherical shell distribution so orb glows with volume
                target_r = 0.085
                dx = -px
                dy = -py
                dz = 0.19 - pz
                dist3 = torch.sqrt(dx * dx + dy * dy + dz * dz + 1e-6)
                pull = 38.0 * (dist3 - target_r * 0.4)
                vx = (vx + (dx / dist3) * pull * sdt - py * 4.5 * sdt) * (1.0 - 7.5 * sdt)
                vy = (vy + (dy / dist3) * pull * sdt + px * 4.5 * sdt) * (1.0 - 7.5 * sdt)
                vz = (vz + (dz / dist3) * pull * sdt) * (1.0 - 7.5 * sdt)
            else:
                # Exact Chladni Standing-Wave Potential Force: F = -k * grad(E^2)
                rot_phase = 0.05 * t if mode_id != 7 else 0.03 * (t - 16.0)
                E0 = eval_chladni_mode(lut, zeros, max_x, n_pts, mode_id, px, py, rot_phase)
                Ex = eval_chladni_mode(lut, zeros, max_x, n_pts, mode_id, px + eps_g, py, rot_phase)
                Ey = eval_chladni_mode(lut, zeros, max_x, n_pts, mode_id, px, py + eps_g, rot_phase)
                gEx = (Ex - E0) / eps_g
                gEy = (Ey - E0) / eps_g

                # Gradient of E^2 pulls particles razor-tight into nodal lines (E=0)!
                # Stronger pull for rapid crisp convergence
                stiffness = 7.5 if mode_id in (3, 4, 5) else 5.8
                if mode_id == 7:
                    # Let explosion expand cleanly for first 0.25s then snap into cathedral symmetry!
                    stiffness = lerp(1.6, 6.8, smoothstep(0.08, 0.75, t_since_ev))

                fx_n = -stiffness * E0 * gEx
                fy_n = -stiffness * E0 * gEy
                # Clamp extreme gradients for stability
                fx_n = torch.clamp(fx_n, -22.0, 22.0)
                fy_n = torch.clamp(fy_n, -22.0, 22.0)

                # Physical acoustic antinode jitter (violent on antinodes, silky calm on nodes!)
                absE = torch.abs(E0)
                jitter_amp = 1.65 * absE + 0.035
                # Subtle tangential shimmer along nodal lines so molten gold feels alive
                fx_t = -gEy * 0.08
                fy_t =  gEx * 0.08

                damp = 6.8 if mode_id in (3, 4, 5) else 5.2
                vx = (vx + (fx_n + fx_t) * sdt + torch.randn(N, device=device) * jitter_amp * math.sqrt(sdt)) * (1.0 - damp * sdt)
                vy = (vy + (fy_n + fy_t) * sdt + torch.randn(N, device=device) * jitter_amp * math.sqrt(sdt)) * (1.0 - damp * sdt)

                # Real 3D Gravity + Acoustic Plate Bounce in Z!
                vz = vz - 4.6 * sdt  # gravity
                # Soft acoustic excitation from antinodes when touching plate
                on_plate = (pz <= 0.002)
                vz = torch.where(on_plate, torch.clamp(vz, min=0.0) + absE * 0.22 * torch.rand(N, device=device), vz)

            # Integrate positions
            px = px + vx * sdt
            py = py + vy * sdt
            pz = pz + vz * sdt

            # Floor collision at z = 0 (elastic subtle bounce)
            below = pz < 0.0
            pz = torch.where(below, torch.zeros_like(pz), pz)
            vz = torch.where(below, -vz * 0.28, vz)

            # Circular obsidian rim boundary containment (r <= 0.962)
            r_now = torch.sqrt(px * px + py * py + 1e-8)
            out_rim = r_now > 0.962
            if out_rim.any():
                nx = px / r_now
                ny = py / r_now
                px = torch.where(out_rim, nx * 0.962, px)
                py = torch.where(out_rim, ny * 0.962, py)
                # Reflect radial velocity gently inward
                vr = vx * nx + vy * ny
                vx = torch.where(out_rim & (vr > 0), vx - 1.45 * vr * nx, vx)
                vy = torch.where(out_rim & (vr > 0), vy - 1.45 * vr * ny, vy)

        # Update Ascension Embers during Act 6 finale
        if t >= 15.95:
            ez = ez + evz * dt
            ex = ex + torch.sin(t * 1.1 + ephase) * 0.03 * dt
            ey = ey + torch.cos(t * 0.9 + ephase) * 0.03 * dt
            wrap = ez > 1.05
            if wrap.any():
                ez = torch.where(wrap, torch.rand(NE, device=device) * 0.06, ez)

        # Skip full rendering if --keyframes-only and this frame isn't a keyframe
        # (Wait: run trail decay for 6 frames leading up to each keyframe so motion trails look authentic!)
        need_render = (not args.keyframes_only)
        near_kf = False
        if args.keyframes_only:
            for kff in kf_frames:
                if 0 <= (kff - fidx) <= 8:
                    near_kf = True
                    break
            if not near_kf:
                continue

        # ======================================================================
        # OPTICAL RENDERING PIPELINE (Linear HDR float32 on RTX 3060)
        # ======================================================================
        tilt_deg, azim_rad, cam_dist, focal_dist, cy_frac = get_camera(t)
        cam_pos, c_right, c_up, c_fwd = get_camera_basis(tilt_deg, azim_rad, cam_dist, device)
        cx_px = W * 0.50
        cy_px = H * cy_frac

        # ---- LAYER 1: RAY-PLANE INTERSECTION FOR 3D OBSIDIAN DISC & MACHINED GOLD RIM ----
        # Ray direction for every pixel (H, W)
        du = (gx - cx_px) / focal_len_px
        dv = -(gy - cy_px) / focal_len_px
        ray_z = c_fwd[2] + du * c_right[2] + dv * c_up[2]
        # Intersection with plane z = 0
        t_hit = -cam_pos[2] / torch.where(torch.abs(ray_z) < 1e-5, torch.full_like(ray_z, -1e-5), ray_z)
        valid_plane = t_hit > 0.05
        hit_x = cam_pos[0] + t_hit * (c_fwd[0] + du * c_right[0] + dv * c_up[0])
        hit_y = cam_pos[1] + t_hit * (c_fwd[1] + du * c_right[1] + dv * c_up[1])
        hit_r = torch.sqrt(hit_x * hit_x + hit_y * hit_y + 1e-8)
        hit_th = torch.atan2(hit_y, hit_x)

        canvas = bg_base.clone()

        # Soft museum spotlight spill on surrounding chamber floor (deep velvety contrast!)
        floor_spill = torch.exp(-hit_r * hit_r * 0.85) * valid_plane.float()
        canvas[0] += floor_spill * 0.011
        canvas[1] += floor_spill * 0.010
        canvas[2] += floor_spill * 0.013

        # Glossy Obsidian Acoustic Plate (r <= 1.00)
        disc_mask = torch.clamp((1.004 - hit_r) * 180.0, 0.0, 1.0) * valid_plane.float()
        grooves = 0.5 + 0.5 * torch.sin(hit_r * 260.0)
        key_sheen = torch.exp(-((hit_x + 0.35) ** 2 + (hit_y - 0.35) ** 2) * 1.6)
        obs_r = 0.0035 + 0.012 * key_sheen + 0.0018 * grooves
        obs_g = 0.0040 + 0.011 * key_sheen + 0.0018 * grooves
        obs_b = 0.0070 + 0.014 * key_sheen + 0.0026 * grooves
        canvas[0] = canvas[0] * (1.0 - disc_mask) + obs_r * disc_mask
        canvas[1] = canvas[1] * (1.0 - disc_mask) + obs_g * disc_mask
        canvas[2] = canvas[2] * (1.0 - disc_mask) + obs_b * disc_mask

        # Subtle glowing acoustic standing-wave caustic field etched softly on the obsidian glass
        if mode_id not in (0, 6):
            caustic_strength = 0.095 if mode_id != 7 else 0.145
            rot_phase = 0.05 * t if mode_id != 7 else 0.03 * (t - 16.0)
            # Only evaluate on disc pixels (downsample 2x for speed then upsample? Full-res is only 2M px -> ~1.5ms!)
            E_surf = eval_chladni_mode(lut, zeros, max_x, n_pts, mode_id, hit_x, hit_y, rot_phase)
            nodal_glow = torch.exp(-(E_surf * E_surf) * 28.0) * disc_mask * caustic_strength
            canvas[0] += nodal_glow * 1.00
            canvas[1] += nodal_glow * 0.68
            canvas[2] += nodal_glow * 0.24

        # Precision Beveled Brushed-Gold Rim (1.000 <= r <= 1.032)
        rim_profile = torch.exp(-((hit_r - 1.016) / 0.012) ** 2) * valid_plane.float()
        rim_spec = 0.45 + 0.85 * (0.5 + 0.5 * torch.cos(hit_th - 0.85 - 0.15 * t)) ** 2
        rim_sharp = torch.exp(-((hit_r - 1.004) / 0.0035) ** 2) * valid_plane.float()
        canvas[0] += (rim_profile * 0.42 * rim_spec + rim_sharp * 0.55)
        canvas[1] += (rim_profile * 0.31 * rim_spec + rim_sharp * 0.43)
        canvas[2] += (rim_profile * 0.14 * rim_spec + rim_sharp * 0.22)

        # Ultra-thin Engraved Outer Compass Ring & 72 Micro-Ticks (1.06 <= r <= 1.09)
        tick_band = ((hit_r >= 1.058) & (hit_r <= 1.084) & valid_plane).float()
        tick_wave = (torch.cos(hit_th * 72.0) > 0.92).float()
        major_tick = ((hit_r >= 1.052) & (hit_r <= 1.096) & valid_plane).float() * (torch.cos(hit_th * 12.0) > 0.985).float()
        ticks = (tick_band * tick_wave * 0.14 + major_tick * 0.32)
        canvas[0] += ticks * 0.90
        canvas[1] += ticks * 0.74
        canvas[2] += ticks * 0.44

        # Active Glowing Frequency Progress Arc around outer ring (r = 1.115)
        prog_ang = (t / DURATION) * (2.0 * math.pi)
        ang_0_2pi = (hit_th + math.pi * 0.5) % (2.0 * math.pi)
        arc_line = torch.exp(-((hit_r - 1.118) / 0.0035) ** 2) * valid_plane.float()
        arc_active = (ang_0_2pi <= prog_ang).float()
        canvas[0] += arc_line * (0.06 + 0.55 * arc_active)
        canvas[1] += arc_line * (0.05 + 0.42 * arc_active)
        canvas[2] += arc_line * (0.04 + 0.20 * arc_active)

        # Expanding Chromatic Acoustic Shockwave Rings on Beats!
        for st in SHOCK_TIMES:
            dt_s = t - st
            if 0.0 <= dt_s <= 1.15:
                r_wave = dt_s * 1.35
                fade = (1.0 - dt_s / 1.15) ** 1.8
                # Chromatic dispersion: outer ice-cyan fringe, inner warm gold core
                w_gold = torch.exp(-((hit_r - r_wave) / 0.022) ** 2) * valid_plane.float() * fade
                w_cyan = torch.exp(-((hit_r - (r_wave + 0.018)) / 0.016) ** 2) * valid_plane.float() * fade
                amp_s = 1.15 if abs(st - 16.0) < 0.01 else 0.72
                canvas[0] += (w_gold * 1.05 + w_cyan * 0.25) * amp_s
                canvas[1] += (w_gold * 0.74 + w_cyan * 0.68) * amp_s
                canvas[2] += (w_gold * 0.28 + w_cyan * 1.10) * amp_s

        # ---- LAYER 2 & 3: PROJECT 3D PARTICLES + MIRROR REFLECTIONS + MACRO DOF BOKEH ----
        def project_pts(x3, y3, z3):
            dx = x3 - cam_pos[0]
            dy = y3 - cam_pos[1]
            dz = z3 - cam_pos[2]
            cz = dx * c_fwd[0] + dy * c_fwd[1] + dz * c_fwd[2]
            cx = dx * c_right[0] + dy * c_right[1] + dz * c_right[2]
            cy = dx * c_up[0] + dy * c_up[1] + dz * c_up[2]
            inv_z = focal_len_px / torch.clamp(cz, min=0.15)
            u = cx_px + cx * inv_z
            v = cy_px - cy * inv_z
            return u, v, cz

        # Particle velocity -> luminous energy boost + iridescent diamond-ice highlight on fast leaps
        speed = torch.sqrt(vx * vx + vy * vy + vz * vz + 1e-6)
        energy = torch.clamp(speed * 0.65 + pz * 2.2, 0.0, 1.0)

        # Blend rich 24K gold with subtle sapphire-diamond glint on airborne leaps
        ice_col = torch.tensor([[0.48, 0.82, 1.18]], device=device)
        p_col = p_base_col * (1.0 - 0.38 * energy.unsqueeze(1)) + ice_col * (0.38 * energy.unsqueeze(1))
        if mode_id == 6:
            # Smooth golden-ivory luminous singularity core (controlled HDR so it glows richly without harsh white clipping)
            p_col = p_col * 0.65 + torch.tensor([[0.85, 0.72, 0.52]], device=device) * 0.45
        elif mode_id == 7:
            p_col = p_col * 1.15

        p_weight = p_bright * (0.20 + 0.34 * energy)

        # 2A. Polished Obsidian Mirror Reflections for particles hovering in 3D air (z > 0.008)
        refl_mask = pz > 0.008
        if refl_mask.any():
            ru, rv, rcz = project_pts(px[refl_mask], py[refl_mask], -pz[refl_mask])
            r_fade = torch.exp(-pz[refl_mask] * 3.5) * 0.28
            refl_buf = torch.zeros((3, H, W), device=device, dtype=torch.float32)
            splat_particles_bilinear(refl_buf, ru, rv, p_col[refl_mask], p_weight[refl_mask] * r_fade, H, W)
            # Soften mirror reflection slightly (obsidian glass roughness)
            refl_small = F.interpolate(refl_buf.unsqueeze(0), scale_factor=0.5, mode='bilinear', align_corners=False)
            refl_small = sep_blur(refl_small, 2.0, device)
            canvas += F.interpolate(refl_small, size=(H, W), mode='bilinear', align_corners=False).squeeze(0) * disc_mask

        # 2B. Primary 90,000 Particles: Split into Crisp In-Focus Core + Shallow-DOF Bokeh Layer
        pu, pv, pcz = project_pts(px, py, pz)
        # Depth-of-field circle of confusion (strongest during 44° macro shot!)
        dof_strength = smoothstep(18.0, 44.0, tilt_deg)
        coc = torch.abs(pcz - focal_dist) * (1.8 * dof_strength)
        in_focus_w = torch.clamp(1.0 - coc * 1.4, 0.15, 1.0)
        bokeh_w = torch.clamp(coc * 1.1, 0.0, 1.0)

        p_sharp_buf = torch.zeros((3, H, W), device=device, dtype=torch.float32)
        splat_particles_bilinear(p_sharp_buf, pu, pv, p_col, p_weight * in_focus_w, H, W)

        # Out-of-focus golden bokeh circles (rendered at half-res with soft bokeh blur for creamy Leica feel!)
        if dof_strength > 0.08:
            bokeh_buf = torch.zeros((3, H // 2, W // 2), device=device, dtype=torch.float32)
            splat_particles_bilinear(bokeh_buf, pu * 0.5, pv * 0.5, p_col, p_weight * bokeh_w * 0.65, H // 2, W // 2)
            bokeh_blur = sep_blur(bokeh_buf.unsqueeze(0), 3.6, device)
            p_sharp_buf += F.interpolate(bokeh_blur, size=(H, W), mode='bilinear', align_corners=False).squeeze(0)

        # 2C. Ascension Embers (Act 6 Golden Starlight Rising Dust)
        if t >= 15.95:
            ember_fade = smoothstep(15.95, 16.60, t)
            eu, ev, ecz = project_pts(ex, ey, ez)
            twinkle = 0.55 + 0.45 * torch.sin(t * 7.0 + ephase)
            e_col = torch.tensor([[1.05, 0.82, 0.42]], device=device).expand(NE, 3)
            ew = e_bright * twinkle * ember_fade * (1.0 - ez / 1.10).clamp(0.0, 1.0) * 0.30
            splat_particles_bilinear(p_sharp_buf, eu, ev, e_col, ew, H, W)

        # Temporal Motion-Persistence Trail Buffer (silky golden ribbons during transitions!)
        trail_decay = 0.56 if (mode_id in (0, 6) or t_since_ev < 0.75) else 0.34
        trail_buf = trail_buf * trail_decay + p_sharp_buf
        hdr = canvas + trail_buf * 0.88 + p_sharp_buf * 0.55

        # ---- LAYER 4 & 5: MULTI-SCALE HDR BLOOM + VOLUMETRIC GOD RAYS + ANAMORPHIC FLARE ----
        hdr_4d = hdr.unsqueeze(0)
        # Extract bright highlights above threshold for clean cinema bloom
        bright = torch.clamp(hdr_4d - 0.28, min=0.0)
        b_half = F.interpolate(bright, scale_factor=0.5, mode='bilinear', align_corners=False)
        b_quar = F.interpolate(b_half, scale_factor=0.5, mode='bilinear', align_corners=False)

        bloom_tight = sep_blur(b_half, 3.2, device)
        bloom_mid = sep_blur(b_quar, 6.5, device)
        bloom_wide = sep_blur(b_quar, 18.0, device)

        # Horizontal Anamorphic Cinema Flare (stronger on beat impacts & finale!)
        flare_boost = 0.22
        for st in SHOCK_TIMES:
            if 0.0 <= (t - st) <= 0.65:
                flare_boost += 0.55 * (1.0 - (t - st) / 0.65) ** 2
        if mode_id == 6:
            flare_boost += 0.45
        anamorphic = anamorphic_streak(b_quar, 28.0, 1.2, device) * flare_boost

        # Volumetric God Rays during 963 Hz Climax & Singularity Orb
        god_strength = 0.0
        if mode_id == 6:
            god_strength = 0.42 * smoothstep(15.40, 15.85, t)
        elif mode_id == 7:
            god_strength = 0.72 * (0.48 + 0.52 * math.exp(-(t - 16.0) * 0.42))
        god_rays = radial_god_rays(b_quar, 0.50, cy_frac, god_strength, device, steps=30)

        bloom_total = (
            F.interpolate(bloom_tight, size=(H, W), mode='bilinear', align_corners=False) * 0.52
            + F.interpolate(bloom_mid, size=(H, W), mode='bilinear', align_corners=False) * 0.42
            + F.interpolate(bloom_wide, size=(H, W), mode='bilinear', align_corners=False) * 0.28
            + F.interpolate(anamorphic, size=(H, W), mode='bilinear', align_corners=False) * 0.45
            + F.interpolate(god_rays, size=(H, W), mode='bilinear', align_corners=False) * 0.85
        ).squeeze(0)

        hdr_final = hdr + bloom_total

        # Subtle Optical Chromatic Aberration (1px radial RGB dispersion on high-energy peaks)
        if flare_boost > 0.30:
            ca_shift = 2
            hdr_r = torch.roll(hdr_final[0], shifts=ca_shift, dims=1)
            hdr_b = torch.roll(hdr_final[2], shifts=-ca_shift, dims=1)
            hdr_final = torch.stack([hdr_r, hdr_final[1], hdr_b], dim=0)

        # ACES Filmic Tone Mapping + Gamma 2.2
        exposure = 1.28
        ldr = aces_filmic(hdr_final * exposure)
        ldr = torch.pow(torch.clamp(ldr, 1e-6, 1.0), 1.0 / 2.2)

        # Subtle Monochromatic 35mm Cinema Film Grain (prevents H.264 dark-gradient banding!)
        grain = (torch.randn((1, H, W), device=device) * 0.011)
        ldr = torch.clamp(ldr + grain, 0.0, 1.0)

        # ---- LAYER 6: MUSEUM SERIF TYPOGRAPHY COMPOSITE DIRECTLY ON GPU (ZERO CPU COPY OVERHEAD!) ----
        if args.keyframes_only and (fidx not in kf_frames):
            continue

        top_t, bot_t = typo.render_overlay_gpu(t, freq_smooth, state_label, device)
        ta = top_t[3:4]
        ldr[:, 0:380, :] = ldr[:, 0:380, :] * (1.0 - ta) + top_t[:3] * ta
        if bot_t is not None:
            ba = bot_t[3:4]
            ldr[:, 1300:1550, :] = ldr[:, 1300:1550, :] * (1.0 - ba) + bot_t[:3] * ba

        comp_rgb = (ldr.permute(1, 2, 0) * 255.0).byte().cpu().numpy()

        # Save keyframe if requested
        if fidx in kf_frames:
            kf_path = os.path.join(args.out_dir, f"kf_{len(kf_saved)+1:02d}_t{t:05.2f}.jpg")
            Image.fromarray(comp_rgb).save(kf_path, quality=92)
            kf_saved.append((t, kf_path, comp_rgb))
            print(f"[KF] saved {kf_path}", flush=True)

        if proc is not None:
            proc.stdin.write(comp_rgb.tobytes())

        if (fidx + 1) % max(1, args.fps * 2) == 0:
            elapsed = time.time() - t_start_wall
            fps_eff = (fidx + 1) / max(1e-3, elapsed)
            print(f"[Render] frame {fidx+1}/{total_frames} (t={t:.2f}s) | {fps_eff:.1f} fps | elapsed {elapsed:.1f}s", flush=True)

    if proc is not None:
        proc.stdin.close()
        proc.wait()
        print(f"[DONE] Video saved -> {out_mp4} in {time.time()-t_start_wall:.1f}s", flush=True)

    # Build 3x3 Keyframe Contact Sheet for Gate 2 Visual Audit
    if kf_saved:
        tw, th = 360, 640
        cols, rows = 3, 3
        sheet = Image.new("RGB", (tw * cols, th * rows + 36 * rows), (12, 12, 16))
        draw_s = ImageDraw.Draw(sheet)
        for idx, (kt, kp, arr) in enumerate(kf_saved[:9]):
            r_i, c_i = divmod(idx, cols)
            thumb = Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS)
            y0 = r_i * (th + 36)
            sheet.paste(thumb, (c_i * tw, y0))
            draw_s.text((c_i * tw + 12, y0 + th + 8), f"KF{idx+1:02d}  t={kt:.2f}s", fill=(230, 210, 170))
        sheet_path = os.path.join(args.out_dir, "b003_gate2_9frames.jpg")
        sheet.save(sheet_path, quality=92)
        print(f"[SHEET] saved -> {sheet_path}", flush=True)


if __name__ == "__main__":
    main()
