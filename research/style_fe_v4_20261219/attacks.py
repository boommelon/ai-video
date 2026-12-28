"""Read only the first eight seconds of source audio on Windows. No audio files written."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


def detect(stereo):
    # Same 20 ms onset criterion as _lib/audio_anatomy.py:analyze_audio,
    # local p90 estimated on this excerpt, not on the whole track.
    mono = stereo.astype(np.float64).mean(axis=1)
    n = len(mono) // 960
    if n == 0:
        return {"error": "empty"}
    rms = np.sqrt(np.mean(mono[:n * 960].reshape(n, 960)**2, axis=1) + 1e-12)
    db = 20 * np.log10(np.maximum(rms, 1e-6))
    diff = np.maximum(0, np.diff(db, prepend=db[0]))
    floor = max(-34., float(np.percentile(db, 90)) - 6)
    idx = np.flatnonzero((diff >= 8) & (db >= floor) & (diff > np.r_[0, diff[:-1]])
                         & (diff >= np.r_[diff[1:], 0]))
    return {"window_ms": n * 20, "floor_db": round(floor, 3), "attacks_ms": (idx * 20).tolist()}


def measure(path, ffmpeg):
    result = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-threads", "1", "-i", str(path),
                             "-map", "0:a:0", "-t", "8", "-vn", "-ac", "2", "-ar", "48000",
                             "-f", "f32le", "pipe:1"], capture_output=True)
    if result.returncode or result.stderr:
        return {"error": "decode"}
    return detect(np.frombuffer(result.stdout, dtype="<f4").reshape(-1, 2))


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Use only on Windows")
    import imageio_ffmpeg as io
    from probe import sha256, source_path

    version = io.get_ffmpeg_version()
    for key, value in json.loads(Path("paths.json").read_text()).items():
        source = source_path(key, value)
        print(json.dumps(dict(id=key, ffmpeg=version, source_sha256=sha256(source),
                              **measure(source, io.get_ffmpeg_exe()))), flush=True)
