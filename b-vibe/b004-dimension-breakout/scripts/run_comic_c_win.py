import os, shutil, subprocess

FFMPEG = r"E:\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
WORK = r"E:\tools\b004_comic_render"
AUDIO = r"E:\tools\b004_render\b004_master_audio.wav"
DESKTOP = r"E:\video\B线-抖音Vibe\b004-dimension-breakout"

os.makedirs(DESKTOP, exist_ok=True)
vid_only = os.path.join(WORK, "b004_comic_video_only.mp4")
master_mp4 = os.path.join(WORK, "b004_comic_c_1080p60.mp4")
preview_mp4 = os.path.join(WORK, "b004_comic_c_preview.mp4")
cover_jpg = os.path.join(WORK, "b004_comic_c_cover_1080p.jpg")

print("=== [1/4] Rendering 1080x1920@60fps Comic-C via Remotion on i9 ===", flush=True)
subprocess.run(["node", os.path.join(WORK, "render_b004_comic_win.mjs")], cwd=WORK, check=True)

print("=== [2/4] Muxing b004_master_audio.wav (-14.3 LUFS locked!) ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-i", vid_only,
    "-i", AUDIO,
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
    "-shortest", "-movflags", "+faststart",
    master_mp4,
], check=True)

print("=== [3/4] Encoding <=3MB 720p30 +faststart Mobile Preview ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-i", master_mp4,
    "-vf", "scale=720:1280:flags=lanczos,fps=30",
    "-c:v", "libx264", "-preset", "slow", "-b:v", "860k", "-maxrate", "1050k", "-bufsize", "1600k",
    "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
    "-movflags", "+faststart",
    preview_mp4,
], check=True)

print("=== [4/4] Extracting 1080p cover (t=15.10s BOOM! climax) & archiving ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-ss", "15.10", "-i", master_mp4,
    "-frames:v", "1", "-q:v", "2",
    cover_jpg,
], check=True)

for src in (master_mp4, preview_mp4, cover_jpg):
    shutil.copy2(src, os.path.join(DESKTOP, os.path.basename(src)))

print(
    f"=== ALL DONE! Master={os.path.getsize(master_mp4)/1048576:.2f}MB | Preview={os.path.getsize(preview_mp4)/1048576:.2f}MB ===",
    flush=True,
)
