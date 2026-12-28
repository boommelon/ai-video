"""Python / PIL Unified Style Skin Engine (_lib/visual_atoms/skins_py.py).

Reads `_lib/visual_atoms/skins.json` (single source of truth shared with Remotion
`_lib/src/StyleSkins.tsx`) and renders tactile high-craft backdrops for all 8 worlds
without requiring PyTorch/CUDA — ideal for Skia/PIL pipelines, storyboards & covers.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SKINS_JSON = Path(__file__).resolve().parent / "skins.json"


def _hex_rgb(h: str) -> tuple[int, int, int]:
    s = h.strip().lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def load_skins() -> dict[str, dict[str, Any]]:
    return json.loads(SKINS_JSON.read_text(encoding="utf-8"))["skins"]


def list_skin_ids() -> list[str]:
    return list(load_skins().keys())


def get_skin(skin_id: str) -> dict[str, Any]:
    skins = load_skins()
    if skin_id not in skins:
        raise ValueError(f"Unknown skin '{skin_id}'. Valid: {', '.join(skins.keys())}")
    return dict(skins[skin_id])


def _add_grain(img: Image.Image, opacity: float, dark: bool = False, seed: int = 7) -> Image.Image:
    if opacity <= 0.002:
        return img
    rng = np.random.default_rng(seed)
    w, h = img.size
    # Low-res tile upsampled slightly for organic paper/film tooth instead of harsh digital noise
    gh, gw = max(2, h // 2), max(2, w // 2)
    n = rng.normal(0.0, 1.0, (gh, gw)).astype(np.float32)
    n = np.asarray(
        Image.fromarray(np.clip((n * 42 + 128), 0, 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR),
        dtype=np.float32,
    ) - 128.0
    arr = np.asarray(img, dtype=np.float32)
    amp = opacity * (1.8 if dark else 1.45)
    arr += (n * amp)[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def _radial_gradient(w: int, h: int, center: tuple[float, float], inner: tuple[int, int, int], outer: tuple[int, int, int]) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * center[0], h * center[1]
    d = np.sqrt(((xx - cx) / max(1.0, w * 0.72)) ** 2 + ((yy - cy) / max(1.0, h * 0.72)) ** 2)
    t = np.clip(d, 0.0, 1.0)[..., None]
    c0 = np.array(inner, dtype=np.float32)
    c1 = np.array(outer, dtype=np.float32)
    rgb = c0 * (1.0 - t) + c1 * t
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")


def _draw_halftone(overlay: Image.Image, box: tuple[int, int, int, int], color_rgba: tuple[int, int, int, int], spacing: int = 20, radius: float = 3.4, angle_deg: float = 20.0) -> None:
    x0, y0, x1, y1 = box
    bw, bh = max(1, x1 - x0), max(1, y1 - y0)
    # 2x supersampled anti-aliased halftone dots (silky crisp circles at any tile size!)
    ss = 2
    sub = Image.new("RGBA", (bw * ss, bh * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(sub, "RGBA")
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    diag = int(math.hypot(bw, bh))
    cx, cy = bw * 0.5 * ss, bh * 0.5 * ss
    steps = diag // spacing + 2
    r_ss = radius * ss
    sp_ss = spacing * ss
    for i in range(-steps, steps + 1):
        for j in range(-steps, steps + 1):
            lx, ly = i * sp_ss, j * sp_ss
            px = cx + lx * ca - ly * sa
            py = cy + lx * sa + ly * ca
            if -r_ss <= px <= bw * ss + r_ss and -r_ss <= py <= bh * ss + r_ss:
                d.ellipse([px - r_ss, py - r_ss, px + r_ss, py + r_ss], fill=color_rgba)
    sub_down = sub.resize((bw, bh), Image.Resampling.LANCZOS)
    overlay.alpha_composite(sub_down, dest=(x0, y0))


def render_skin_surface(skin_id: str, width: int = 1080, height: int = 1920, seed: int = 7) -> Image.Image:
    """Render a tactile, high-craft RGB backdrop matching the requested unified StyleSkin."""
    sk = get_skin(skin_id)
    bg = _hex_rgb(sk["bg"])
    ink = _hex_rgb(sk["ink"])
    ink_m = _hex_rgb(sk["inkMuted"])
    acc = _hex_rgb(sk["accent"])
    acc2 = _hex_rgb(sk["accent2"])
    hi = _hex_rgb(sk["highlight"])

    if skin_id == "risograph_editorial":
        img = _radial_gradient(width, height, (0.24, 0.2), (255, 253, 246), (231, 223, 204))
        ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov, "RGBA")
        d.polygon([(int(width * 0.60), 0), (width, 0), (width, int(height * 0.36))], fill=(*acc, 42))
        rr = int(min(width, height) * 0.42)
        d.ellipse([-int(rr * 0.4), height - int(rr * 1.15), int(rr * 1.2), height + int(rr * 0.45)], fill=(*acc2, 34))
        _draw_halftone(ov, (0, 0, width, int(height * 0.34)), (*acc, 56), spacing=22, radius=3.5, angle_deg=15)
        _draw_halftone(ov, (0, int(height * 0.68), width, height), (*acc2, 50), spacing=26, radius=3.2, angle_deg=75)
        for cx, cy in ((42, 42), (width - 42, height - 42)):
            d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], outline=(*ink, 110), width=2)
            d.line([(cx - 16, cy), (cx + 16, cy)], fill=(*ink, 110), width=2)
            d.line([(cx, cy - 16), (cx, cy + 16)], fill=(*ink, 110), width=2)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        return _add_grain(img, sk["grainOpacity"], dark=False, seed=seed)

    if skin_id == "bauhaus_constructivist":
        img = Image.new("RGB", (width, height), bg)
        d = ImageDraw.Draw(img, "RGBA")
        for r in (0.2, 0.4, 0.6, 0.8):
            d.line([(int(width * r), 0), (int(width * r), int(height * 0.87))], fill=(*ink, 36), width=2)
        for r in (0.22, 0.44, 0.66):
            d.line([(0, int(height * r)), (width, int(height * r))], fill=(*ink, 36), width=2)
        d.polygon([(int(width * 0.46), 0), (width, 0), (width, int(height * 0.56))], fill=(*acc, 240))
        d.rectangle([0, int(height * 0.87), width, height], fill=ink)
        cx, cy = int(width * 0.16), int(height * 0.87)
        r1 = int(min(width, height) * 0.15)
        r2 = int(r1 * 0.42)
        d.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], fill=acc2)
        d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=hi)
        d.rectangle([0, 0, 16, int(height * 0.87)], fill=ink)
        return _add_grain(img, sk["grainOpacity"], dark=False, seed=seed)

    if skin_id == "braun_hardware_panel":
        yy = np.linspace(0, 1, height, dtype=np.float32)[:, None]
        xx = np.linspace(0, 1, width, dtype=np.float32)[None, :]
        t = np.clip(0.58 * yy + 0.42 * xx, 0, 1)[..., None]
        c0 = np.array([236, 234, 228], dtype=np.float32)
        c1 = np.array([196, 192, 182], dtype=np.float32)
        arr = c0 * (1 - t) + c1 * t
        # Subtle horizontal brushed lines
        rng = np.random.default_rng(seed)
        streak = rng.normal(0, 1.8, (height, 1, 1)).astype(np.float32)
        img = Image.fromarray(np.clip(arr + streak, 0, 255).astype(np.uint8), mode="RGB")
        ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov, "RGBA")
        d.rounded_rectangle([24, 24, width - 24, height - 24], radius=24, outline=(255, 255, 255, 190), width=2)
        d.rounded_rectangle([26, 26, width - 26, height - 26], radius=22, outline=(120, 116, 108, 130), width=2)
        for row in range(5):
            for col in range(8):
                px = width - 190 + col * 18
                py = 56 + row * 16
                d.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(48, 52, 58, 210))
        d.ellipse([58, 54, 76, 72], fill=(*acc, 240))
        for i in range(25):
            tx = int(64 + i * ((width - 128) / 24))
            tall = i % 4 == 0
            d.line([(tx, height - 52), (tx, height - (70 if tall else 60))], fill=acc if i == 18 else (*ink_m, 120), width=3 if tall else 2)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        return _add_grain(img, sk["grainOpacity"], dark=False, seed=seed)

    if skin_id == "sumie_ink_scroll":
        img = _radial_gradient(width, height, (0.5, 0.35), (250, 245, 235), (222, 210, 184))
        ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov, "RGBA")
        # Layered soft mountain washes
        pts1 = [(-20, int(height * 0.72)), (int(width * 0.24), int(height * 0.56)), (int(width * 0.52), int(height * 0.68)), (int(width * 0.8), int(height * 0.58)), (width + 20, int(height * 0.66)), (width + 20, height), (-20, height)]
        d.polygon(pts1, fill=(*acc2, 34))
        pts2 = [(-20, int(height * 0.82)), (int(width * 0.36), int(height * 0.68)), (int(width * 0.68), int(height * 0.78)), (width + 20, int(height * 0.70)), (width + 20, height), (-20, height)]
        d.polygon(pts2, fill=(*ink, 42))
        ov = ov.filter(ImageFilter.GaussianBlur(radius=6))
        d2 = ImageDraw.Draw(ov, "RGBA")
        mr = int(min(width, height) * 0.14)
        mcx, mcy = int(width * 0.76), int(height * 0.23)
        d2.ellipse([mcx - mr, mcy - mr, mcx + mr, mcy + mr], fill=(*acc, 28))
        d2.line([(36, 32), (36, height - 32)], fill=(*ink, 72), width=2)
        d2.line([(width - 36, 32), (width - 36, height - 32)], fill=(*ink, 72), width=2)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        return _add_grain(img, sk["grainOpacity"], dark=False, seed=seed)

    if skin_id == "cutpaper_shadowbox":
        img = _radial_gradient(width, height, (0.5, 0.24), (72, 98, 114), (20, 30, 42))
        ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        # Soft drop-shadowed stacked hills
        for poly, col in (
            ([(-20, int(height * 0.72)), (int(width * 0.35), int(height * 0.59)), (int(width * 0.74), int(height * 0.69)), (width + 20, int(height * 0.63)), (width + 20, height), (-20, height)], (77, 111, 102, 255)),
            ([(-20, int(height * 0.82)), (int(width * 0.54), int(height * 0.72)), (width + 20, int(height * 0.80)), (width + 20, height), (-20, height)], (*acc, 240)),
        ):
            sh = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            ImageDraw.Draw(sh, "RGBA").polygon([(x, y + 10) for x, y in poly], fill=(8, 12, 18, 140))
            sh = sh.filter(ImageFilter.GaussianBlur(radius=14))
            ov = Image.alpha_composite(ov, sh)
            ImageDraw.Draw(ov, "RGBA").polygon(poly, fill=col)
        # Cardstock museum frame bezel
        bezel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bezel, "RGBA")
        surf = _hex_rgb(sk["surface"])
        pad = 44
        bd.rectangle([0, 0, width, pad], fill=(*surf, 255))
        bd.rectangle([0, height - pad, width, height], fill=(*surf, 255))
        bd.rectangle([0, 0, pad, height], fill=(*surf, 255))
        bd.rectangle([width - pad, 0, width, height], fill=(*surf, 255))
        bsh = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(bsh, "RGBA").rectangle([pad, pad, width - pad, height - pad], outline=(10, 14, 20, 150), width=16)
        bsh = bsh.filter(ImageFilter.GaussianBlur(radius=12))
        ov = Image.alpha_composite(ov, bsh)
        ov = Image.alpha_composite(ov, bezel)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        return _add_grain(img, sk["grainOpacity"], dark=True, seed=seed)

    if skin_id == "analog_film_35mm":
        img = _radial_gradient(width, height, (0.5, 0.48), (44, 36, 29), bg)
        # Warm amber halation leak
        leak = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        ImageDraw.Draw(leak, "RGBA").ellipse([-width * 0.2, height * 0.05, width * 0.48, height * 0.56], fill=(*acc, 62))
        leak = leak.filter(ImageFilter.GaussianBlur(radius=90))
        img = Image.alpha_composite(img.convert("RGBA"), leak)
        d = ImageDraw.Draw(img, "RGBA")
        rail = max(24, int(width * (0.056 if height > width else 0.048)))
        d.rectangle([0, 0, rail, height], fill=(12, 10, 8, 228))
        d.rectangle([width - rail, 0, width, height], fill=(12, 10, 8, 228))
        sp_h = max(36, int(rail * 1.45))
        hole_h = max(14, int(sp_h * 0.42))
        cnt = max(6, height // sp_h)
        for i in range(cnt):
            sy = int(sp_h * 0.28) + i * (height // cnt)
            d.rounded_rectangle([int(rail * 0.22), sy, int(rail * 0.78), sy + hole_h], radius=max(3, rail // 9), fill=(38, 32, 27, 255), outline=(62, 52, 43, 255), width=max(1, rail // 28))
            d.rounded_rectangle([width - int(rail * 0.78), sy, width - int(rail * 0.22), sy + hole_h], radius=max(3, rail // 9), fill=(38, 32, 27, 255), outline=(62, 52, 43, 255), width=max(1, rail // 28))
        d.rounded_rectangle([rail + 8, 18, width - rail - 8, height - 18], radius=10, outline=(*acc, 92), width=2)
        return _add_grain(img.convert("RGB"), sk["grainOpacity"], dark=True, seed=seed)

    if skin_id == "klein_blueprint_cad":
        img = _radial_gradient(width, height, (0.5, 0.42), (20, 74, 198), (6, 33, 101))
        ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov, "RGBA")
        for x in range(0, width, 24):
            d.line([(x, 0), (x, height)], fill=(*ink, 24 if x % 96 else 72), width=1 if x % 96 else 2)
        for y in range(0, height, 24):
            d.line([(0, y), (width, y)], fill=(*ink, 24 if y % 96 else 72), width=1 if y % 96 else 2)
        d.rectangle([22, 22, width - 22, height - 22], outline=(*ink, 175), width=3)
        d.rectangle([32, 32, width - 32, height - 32], outline=(*ink, 95), width=1)
        for cx, cy in ((22, 22), (width - 22, 22), (22, height - 22), (width - 22, height - 22)):
            d.line([(cx - 12, cy), (cx + 12, cy)], fill=(*acc, 255), width=3)
            d.line([(cx, cy - 12), (cx, cy + 12)], fill=(*acc, 255), width=3)
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
        return _add_grain(img, sk["grainOpacity"], dark=True, seed=seed)

    # pop_manga_zine default
    img = _radial_gradient(width, height, (0.5, 0.45), (255, 251, 242), (234, 222, 199))
    ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    _draw_halftone(ov, (0, 0, width, height), (*hi, 90), spacing=24, radius=3.8, angle_deg=24)
    d = ImageDraw.Draw(ov, "RGBA")
    d.polygon([(0, 0), (int(width * 0.24), 0), (0, int(height * 0.16))], fill=(*acc, 225))
    d.polygon([(width, height), (int(width * 0.72), height), (width, int(height * 0.8))], fill=(*acc2, 220))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    return _add_grain(img, sk["grainOpacity"], dark=False, seed=seed)


if __name__ == "__main__":
    print(json.dumps(list_skin_ids(), ensure_ascii=False))
