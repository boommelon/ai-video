import os, sys, shutil, subprocess

PY = r"E:\tools\music\ACE-Step-1.5\.venv\Scripts\python.exe"
FFMPEG = r"E:\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
SCRIPT = r"E:\tools\b004_render\render_b004_atoms.py"
AUDIO = r"E:\tools\b004_render\b004_master_audio.wav"
OUT_WORK = r"E:\tools\b004_render\final_atoms"
DESKTOP_DELIV = r"E:\video\B线-抖音Vibe\b004-dimension-breakout"

os.makedirs(OUT_WORK, exist_ok=True)
os.makedirs(DESKTOP_DELIV, exist_ok=True)

print("=== [1/3] Rendering 1080x1920 60fps (Visual-Atoms Edition) on RTX 3060 ===", flush=True)
subprocess.run([
    PY, SCRIPT,
    "--mode", "full",
    "--fps", "60",
    "--out-dir", OUT_WORK,
    "--ffmpeg", FFMPEG,
], check=True)

vid_only = os.path.join(OUT_WORK, "b004_video_only.mp4")
master_mp4 = os.path.join(OUT_WORK, "b004_dimension_breakout_1080p60.mp4")
preview_mp4 = os.path.join(OUT_WORK, "b004_dimension_breakout_preview.mp4")

print("=== [2/3] Muxing 1080p60 Broadcast Master ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-i", vid_only,
    "-i", AUDIO,
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
    "-shortest", "-movflags", "+faststart",
    master_mp4,
], check=True)

print("=== [3/3] Creating <=3MB 720p30 +faststart Mobile Preview ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-i", master_mp4,
    "-vf", "scale=720:1280:flags=lanczos,fps=30",
    "-c:v", "libx264", "-preset", "slow", "-b:v", "840k", "-maxrate", "1050k", "-bufsize", "1600k",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
    "-movflags", "+faststart",
    preview_mp4,
], check=True)

for fn in (
    "b004_dimension_breakout_1080p60.mp4",
    "b004_dimension_breakout_preview.mp4",
    "b004_atoms_9frames.jpg",
    "kf_08_s06_climax_ws.jpg",
):
    src = os.path.join(OUT_WORK, fn)
    if os.path.exists(src):
        dst_name = "b004_cover_1080p.jpg" if fn == "kf_08_s06_climax_ws.jpg" else fn
        shutil.copy2(src, os.path.join(DESKTOP_DELIV, dst_name))

sz_m = os.path.getsize(master_mp4) / (1024 * 1024)
sz_p = os.path.getsize(preview_mp4) / (1024 * 1024)
print(f"=== ALL DONE! Master={sz_m:.2f} MB | Preview={sz_p:.2f} MB ===", flush=True)
