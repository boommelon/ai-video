"""Opt-in. Emit a minimal manifest on the cloud. Decode on Windows only."""
from pathlib import Path
import hashlib
import json
import sys

def manifest(table):
    rows = list(table)
    paths = {r["id"]: r["assets"]["video_path"] for r in rows}
    if len(paths) != len(rows):
        raise ValueError("video id must be unambiguous for local measurements")
    return paths


def sampling_rate(fps):
    # Keep native 5 fps sources separate to avoid artificial repeated frames.
    if 5 <= fps <= 240:
        return min(6, int(fps))
    return None

def sample(path):
    import cv2
    import numpy as np
    if not path.is_file():
        return {"error": "missing"}
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        rate = sampling_rate(fps)
        if not rate:
            return {"error":"fps_or_open"}
        frames, diffs, hashes = [], [], []
        prev = None
        i = 0
        while len(frames) < rate * 8 and cap.grab():
            if i == round(len(frames)*fps/rate):
                ok, frame = cap.retrieve()
                if not ok:
                    break
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                # Equal relative areas. Exclude bottom 22% for change only.
                thumb = cv2.resize(gray, (160,100), interpolation=cv2.INTER_AREA)
                if len(frames) % rate == 0:
                    small = cv2.resize(thumb, (9,8), interpolation=cv2.INTER_AREA)
                    hashes.append(np.packbits(small[:,1:] > small[:,:-1]).tobytes().hex())
                active = thumb[:78]
                if prev is not None:
                    delta = cv2.absdiff(active,prev)
                    diffs.append([round(float((delta>t).mean()),5) for t in (16,32)])
                prev = active
                frames.append(i)
            i += 1
        if not diffs:
            return {"error":"no_pairs"}
        return dict(fps=round(fps,6),frame_indices=frames,delta=diffs,dhash=hashes,
                    size=path.stat().st_size,source_sha256=sha256(path))
    finally:
        cap.release()

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda:src.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def source_path(key, value):
    path = Path(value).resolve()
    if path.parent not in [Path("E:/tools/video-ops")/d for d in ("bili_mp4", "xhs_mp4", "dy_ref")] or path.name != key+".mp4":
        raise ValueError(key)
    return path


if __name__ == '__main__':
    if sys.argv[1:] == ["manifest"]:
        path = Path(__file__).resolve().parents[2]/"feature_table_v3.jsonl"
        with path.open(encoding="utf8") as src:
            print(json.dumps(manifest(map(json.loads,src))))
    elif sys.argv[1:] == ["measure"] and sys.platform=="win32":
        import cv2
        cv2.setNumThreads(1)
        paths = json.loads(Path("paths.json").read_text())
        with Path("measurements.jsonl").open("w",encoding="utf8") as dst:
            for key, value in paths.items():
                p = source_path(key, value)
                result = sample(p)
                print(json.dumps(dict(id=key,cv=cv2.__version__,**result)),file=dst,flush=True)
    else:
        sys.exit("Use manifest here or measure on Windows")
