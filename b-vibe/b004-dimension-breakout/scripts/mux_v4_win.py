import os, shutil, subprocess

FFMPEG = r"E:\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
WORK = r"E:\tools\b004_comic_render"
DESKTOP = r"E:\video\B线-抖音Vibe\b004-dimension-breakout"
os.makedirs(DESKTOP, exist_ok=True)

vid = os.path.join(WORK, "b004_v4_video_only.mp4")
aud = os.path.join(WORK, "b004_v4_master_audio.wav")
master = os.path.join(WORK, "b004_v4_clear_1080p60.mp4")
preview = os.path.join(WORK, "b004_v4_clear_preview.mp4")
cover_gap = os.path.join(WORK, "b004_v4_cover_gap_1080p.jpg")
cover_boom = os.path.join(WORK, "b004_v4_cover_boom_1080p.jpg")

subprocess.run([
    FFMPEG, "-y", "-i", vid, "-i", aud,
    "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
    "-shortest", "-movflags", "+faststart", master,
], check=True)

subprocess.run([
    FFMPEG, "-y", "-i", master,
    "-vf", "scale=720:1280:flags=lanczos,fps=30",
    "-c:v", "libx264", "-preset", "slow", "-b:v", "900k", "-maxrate", "1120k", "-bufsize", "1800k",
    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
    "-movflags", "+faststart", preview,
], check=True)

subprocess.run([FFMPEG, "-y", "-ss", "6.50", "-i", master, "-frames:v", "1", "-q:v", "2", cover_gap], check=True)
subprocess.run([FFMPEG, "-y", "-ss", "12.68", "-i", master, "-frames:v", "1", "-q:v", "2", cover_boom], check=True)

for src in (master, preview, cover_gap, cover_boom):
    shutil.copy2(src, os.path.join(DESKTOP, os.path.basename(src)))

print(f"DONE! Master={os.path.getsize(master)/1048576:.2f}MB | Preview={os.path.getsize(preview)/1048576:.2f}MB", flush=True)
