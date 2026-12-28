import os, sys, shutil, subprocess

PY = r"E:\tools\music\ACE-Step-1.5\.venv\Scripts\python.exe"
FFMPEG = r"E:\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
SCRIPT = r"E:\tools\b003_render\render_b003_cuda.py"
AUDIO = r"E:\tools\b003_render\b003_master_audio_v2.wav"
OUT_WORK = r"E:\tools\b003_render\final"
DESKTOP_DELIV = r"E:\video\B线-抖音Vibe\b003-liquid-gold-cymatics"

os.makedirs(OUT_WORK, exist_ok=True)
os.makedirs(DESKTOP_DELIV, exist_ok=True)

# 1. Render full 1080x1920 @ 60fps (1,440 frames) on RTX 3060 CUDA!
print("=== [1/3] Rendering 1080x1920 60fps on RTX 3060 ===", flush=True)
subprocess.run([
    PY, SCRIPT,
    "--fps", "60",
    "--particles", "95000",
    "--embers", "14000",
    "--out-dir", OUT_WORK,
    "--ffmpeg", FFMPEG
], check=True)

vid_only = os.path.join(OUT_WORK, "b003_video_only.mp4")
master_mp4 = os.path.join(OUT_WORK, "b003_liquid_gold_cymatics_1080p60.mp4")
preview_mp4 = os.path.join(OUT_WORK, "b003_liquid_gold_cymatics_preview.mp4")

# 2. Mux lossless video + mastered 48kHz audio -> 1080p60 Broadcast Master
print("=== [2/3] Muxing 1080p60 Master ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-i", vid_only,
    "-i", AUDIO,
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
    "-shortest", "-movflags", "+faststart",
    master_mp4
], check=True)

# 3. Transcode <= 2.8MB 720p30 +faststart Mobile Preview (2-pass bitrate target ~820k video + 128k audio = ~2.7MB!)
print("=== [3/3] Creating <=3MB Mobile Preview ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-i", master_mp4,
    "-vf", "scale=720:1280:flags=lanczos,fps=30",
    "-c:v", "libx264", "-preset", "slow", "-b:v", "760k", "-maxrate", "950k", "-bufsize", "1500k",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
    "-movflags", "+faststart",
    preview_mp4
], check=True)

# 4. Deliver to Windows Desktop B-line archive folder
for fn in ("b003_liquid_gold_cymatics_1080p60.mp4", "b003_liquid_gold_cymatics_preview.mp4", "b003_gate2_9frames.jpg"):
    src = os.path.join(OUT_WORK, fn)
    if os.path.exists(src):
        shutil.copy2(src, os.path.join(DESKTOP_DELIV, fn))

# Copy hero cover frame (KF09 963Hz Cathedral)
for f in os.listdir(OUT_WORK):
    if f.startswith("kf_09_"):
        shutil.copy2(os.path.join(OUT_WORK, f), os.path.join(DESKTOP_DELIV, "b003_cover_1080p.jpg"))
        shutil.copy2(os.path.join(OUT_WORK, f), os.path.join(OUT_WORK, "b003_cover_1080p.jpg"))

sz_m = os.path.getsize(master_mp4) / (1024 * 1024)
sz_p = os.path.getsize(preview_mp4) / (1024 * 1024)
print(f"=== ALL DONE! Master={sz_m:.2f} MB | Preview={sz_p:.2f} MB ===", flush=True)
