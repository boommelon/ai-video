#!/usr/bin/env python3
import os
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw

PROJ = Path("/home/runner/assistant-home/work/ai-video/013-dual-machine-agent")
CHECK = PROJ / "check"
BUNDLE_DIR = PROJ / "out" / "_still_bundle"
CHECK.mkdir(parents=True, exist_ok=True)

env = os.environ.copy()
env["PATH"] = f"/home/runner/tools/node/bin:{env.get('PATH', '')}"

KEYFRAMES = [
    ("kf1_shot1_pain.png", 138, "Shot 1 (4.6s) 3D Collision & Reactor"),
    ("kf2_shot2_proof.png", 456, "Shot 2 (15.2s) 3D Camera & Fiber Laser"),
    ("kf_shot3_cost.png", 684, "Shot 3 (22.8s) 3D Prism & -90% Slam"),
    ("kf3_shot4_arch.png", 1260, "Shot 4 (42.0s) S-Curve 3D Islands"),
    ("kf4_shot5_self.png", 1674, "Shot 5 (55.8s) 3D CoverFlow DoF"),
    ("kf_shot6_cta.png", 1905, "Shot 6 (63.5s) Keynote Open Finale"),
]

if BUNDLE_DIR.exists():
    shutil.rmtree(BUNDLE_DIR)

print("Bundling composition once...")
subprocess.run(
    ["npx", "remotion", "bundle", "src/index.ts", "--out-dir", str(BUNDLE_DIR)],
    cwd=str(PROJ),
    env=env,
    check=True,
)

for fname, fr, label in KEYFRAMES:
    out_png = CHECK / fname
    cmd = [
        "npx", "remotion", "still",
        str(BUNDLE_DIR), "DualMachineAgent013",
        str(out_png),
        f"--frame={fr}",
        "--gl=swangle",
    ]
    print(f"Rendering {fname} (frame {fr})...")
    subprocess.run(cmd, cwd=str(PROJ), env=env, check=True)

shutil.rmtree(BUNDLE_DIR, ignore_errors=True)

# Build a 3x2 6-shot overview sheet (clean bright border)
cols, rows, tw, th = 3, 2, 640, 360
sheet = Image.new("RGB", (cols * tw, rows * th), (226, 232, 240))
dr = ImageDraw.Draw(sheet)
for idx, (fname, fr, label) in enumerate(KEYFRAMES):
    im = Image.open(CHECK / fname).resize((tw - 4, th - 4), Image.Resampling.LANCZOS)
    x, y = (idx % cols) * tw + 2, (idx // cols) * th + 2
    sheet.paste(im, (x, y))
    dr.rectangle([x + 10, y + 10, x + 286, y + 36], fill=(15, 23, 42))
    dr.text((x + 16, y + 16), label, fill=(110, 231, 183))

sheet_path = CHECK / "gate2_overview_6shots.jpg"
sheet.save(sheet_path, quality=92)
print("Saved overview:", sheet_path)
