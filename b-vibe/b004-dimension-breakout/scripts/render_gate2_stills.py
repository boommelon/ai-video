#!/usr/bin/env python3
"""Render 9 real 1080x1920 Remotion stills for b004 Comic-C Gate 2 inspection."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path("/home/runner/assistant-home/work/ai-video/b-vibe/b004-dimension-breakout")
PROJ = ROOT / "comic-remotion"
OUT_DIR = ROOT / "check" / "comic_c_r2"
OUT_DIR.mkdir(parents=True, exist_ok=True)
BUNDLE = PROJ / "dist"
REMOTION = PROJ / "node_modules" / ".bin" / "remotion"

KEYFRAMES = [
    ("kf01_s01_grind", 0.35),
    ("kf02_s01_stuck", 2.55),
    ("kf03_s02_miss", 4.95),
    ("kf04_s03_slash", 6.12),
    ("kf05_s04_shades", 7.45),
    ("kf06_s04_gap", 9.65),
    ("kf07_s05_manga3", 11.45),
    ("kf08_s06_boom", 15.10),
    ("kf09_s07_zine", 18.70),
]

t0 = time.time()
print("[gate2] Bundling Remotion project...", flush=True)
subprocess.run([str(REMOTION), "bundle", "src/index.ts", "--out-dir", "dist"], cwd=PROJ, check=True)
print(f"[gate2] Bundle done in {time.time()-t0:.1f}s", flush=True)

tiles = []
for name, ts in KEYFRAMES:
    frame_idx = int(round(ts * 60))
    out_img = OUT_DIR / f"{name}.jpg"
    print(f"[gate2] Rendering {name} (t={ts:.2f}s, frame={frame_idx})...", flush=True)
    subprocess.run(
        [
            str(REMOTION),
            "still",
            str(BUNDLE),
            "B004ComicC",
            str(out_img),
            f"--frame={frame_idx}",
            "--image-format=jpeg",
            "--jpeg-quality=92",
            "--timeout=60000",
        ],
        cwd=PROJ,
        check=True,
    )
    im = Image.open(out_img).convert("RGB")
    th = im.resize((360, 640), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(th)
    d.rectangle([0, 608, 360, 640], fill=(20, 17, 20))
    d.text((10, 613), f"{name} (t={ts:.2f}s)", fill=(255, 212, 38))
    tiles.append(th)

sheet = Image.new("RGB", (360 * 3, 640 * 3), (20, 17, 20))
for i, th in enumerate(tiles):
    sheet.paste(th, ((i % 3) * 360, (i // 3) * 640))
grid_path = ROOT / "check" / "b004_comic_c_9frames_r2.jpg"
sheet.save(grid_path, quality=93)
print(f"[gate2] Saved {grid_path} in {time.time()-t0:.1f}s!", flush=True)
