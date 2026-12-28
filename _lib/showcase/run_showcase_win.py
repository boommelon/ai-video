import os, shutil, subprocess, tarfile

FFMPEG = r"E:\python\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
WORK = r"E:\tools\b004_comic_render"
DIST_TAR = os.path.join(WORK, "style_showcase_dist.tar.gz")
DIST_DIR = os.path.join(WORK, "dist_showcase")
MUSIC = r"E:\tools\music\out_b004_comic\c1_persona_acid_jazz_120.flac"
DESKTOP = r"E:\video\组件库演示"

os.makedirs(DESKTOP, exist_ok=True)
if os.path.exists(DIST_DIR):
    shutil.rmtree(DIST_DIR)
os.makedirs(DIST_DIR, exist_ok=True)

print("=== [1/5] Extracting dist_showcase ===", flush=True)
with tarfile.open(DIST_TAR, "r:gz") as tf:
    tf.extractall(DIST_DIR)

print("=== [2/5] Rendering StyleAtlas8 + StyleMetaphorReel (1080x1920@30fps, 630f) ===", flush=True)
subprocess.run(["node", os.path.join(WORK, "render_showcase_win.mjs")], cwd=WORK, check=True)

vid_only = os.path.join(WORK, "style_metaphor_reel_video_only.mp4")
atlas_jpg = os.path.join(WORK, "style_atlas_v2_remotion.jpg")
master_mp4 = os.path.join(WORK, "style_metaphor_reel_1080p.mp4")
preview_mp4 = os.path.join(WORK, "style_metaphor_reel_preview.mp4")
audio_wav = os.path.join(WORK, "showcase_21s_14lufs.wav")

print("=== [3/5] Mastering 21.0s 120BPM acid-jazz soundtrack (-14 LUFS) ===", flush=True)
# Trim clean punchy groove from 0.0s..21.0s with gentle 0.08s in / 0.9s out fade & loudnorm
subprocess.run([
    FFMPEG, "-y",
    "-i", MUSIC,
    "-ss", "0.0", "-t", "21.0",
    "-af", "afade=t=in:st=0:d=0.06,afade=t=out:st=20.0:d=1.0,loudnorm=I=-14.0:TP=-1.2:LRA=9",
    "-ar", "48000", "-ac", "2",
    audio_wav,
], check=True)

print("=== [4/5] Muxing 1080p master & encoding <=3MB +faststart preview ===", flush=True)
subprocess.run([
    FFMPEG, "-y",
    "-i", vid_only,
    "-i", audio_wav,
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
    "-shortest", "-movflags", "+faststart",
    master_mp4,
], check=True)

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

print("=== [5/5] Archiving to Desktop ===", flush=True)
for src in (master_mp4, preview_mp4, atlas_jpg):
    shutil.copy2(src, os.path.join(DESKTOP, os.path.basename(src)))

print(
    f"=== ALL DONE! Master={os.path.getsize(master_mp4)/1048576:.2f}MB | "
    f"Preview={os.path.getsize(preview_mp4)/1048576:.2f}MB | "
    f"Atlas={os.path.getsize(atlas_jpg)/1024:.1f}KB ===",
    flush=True,
)
