"""Direct picture delivery, independent of React and optional for existing Studio projects."""
from pathlib import Path
import shutil

from action_select_media import count_frames
from production_spec import local, read


def direct(ep):
    return "production" in ep and ep["production"].get("mode", "direct") == "direct"


def deliver(root, episode, dest):
    from canvas_delivery import normalize_mix, packet_clock, run

    source = local(root, episode["production"]["picture"])
    receipt = read(root, source.with_suffix(".picture.json").relative_to(root).as_posix())
    n, fps = receipt["frames"], episode["fps"]
    doc = read(root, "src/timeline.json") if (root/"src/timeline.json").is_file() else {}
    if not doc.get("hasAudio", bool(doc.get("audioFile"))):
        shutil.copyfile(source, dest)
        return
    if not doc.get("audioFile"):
        raise ValueError("missing audioFile for direct delivery")
    wav = local(root/"public", doc["audioFile"])
    audio = Path(dest).parent / "delivery.m4a"
    normalize_mix(wav, audio, n, fps)
    run("-i", source, "-i", audio, "-map", "0:v:0", "-map", "1:a:0",
        "-c", "copy", "-movflags", "+faststart", dest)
    log = run("-v", "error", "-xerror", "-copyts", "-i", dest, "-map", 0,
              "-c", "copy", "-f", "framecrc", "-").stdout.decode()
    packet_clock(log, n, fps)
    aspect = f"{episode['width']}:{episode['height']}"
    if count_frames(dest, fps, aspect) != n:
        raise ValueError("direct delivery changed picture length")
