#!/usr/bin/env python3
"""Render 9 real 1080x1920 stills for b004 v4 (Clear Story Edition)."""
import subprocess, time
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path("/home/runner/assistant-home/work/ai-video/b-vibe/b004-dimension-breakout")
PROJ = ROOT / "comic-remotion"
OUT_DIR = ROOT / "check" / "v4_clear_r1"
OUT_DIR.mkdir(parents=True, exist_ok=True)
BUNDLE = PROJ / "dist"
REMOTION = PROJ / "node_modules" / ".bin" / "remotion"

KEYFRAMES = [
    ("kf01_clang", 0.54),
    ("kf02_stuck83", 3.48),
    ("kf03_miss", 5.15),
    ("kf04_gap_spotlight", 6.50),
    ("kf05_launch_shades", 7.45),
    ("kf06_behind_wall", 8.55),
    ("kf07_shatter_combo", 11.50),
    ("kf08_iron_collapse", 12.65),
    ("kf09_epilogue", 16.50),
]

t0 = time.time()
subprocess.run([str(REMOTION), "bundle", "src/index.ts", "--out-dir", "dist"], cwd=PROJ, check=True)
tiles = []
for name, ts in KEYFRAMES:
    fi = int(round(ts * 60))
    fp = OUT_DIR / f"{name}.jpg"
    print(f"[v4-gate2] {name} (t={ts:.2f}s, f={fi})...", flush=True)
    subprocess.run([str(REMOTION), "still", str(BUNDLE), "B004ClearStory", str(fp), f"--frame={fi}", "--image-format=jpeg", "--jpeg-quality=92", "--timeout=60000"], cwd=PROJ, check=True)
    im = Image.open(fp).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 608, 360, 640], fill=(20, 17, 20))
    d.text((10, 613), f"{name} (t={ts:.2f}s)", fill=(255, 212, 38))
    tiles.append(im)

sheet = Image.new("RGB", (1080, 1920), (20, 17, 20))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % 3) * 360, (i // 3) * 640))
out = ROOT / "check" / "b004_v4_clear_9frames.jpg"
sheet.save(out, quality=93)
print(f"[v4-gate2] Saved {out} in {time.time()-t0:.1f}s!", flush=True)
