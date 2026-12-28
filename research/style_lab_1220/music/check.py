"""Probe archived previews at low resolution. No video creation or editing."""
import json
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
VIBE = PROJECT / "b-vibe"
FOUR = VIBE / "b004-dimension-breakout"
SRC = FOUR / "comic-remotion/src"
sys.path.insert(0, str(PROJECT / "_lib"))
sys.dont_write_bytecode = True
import visual_ecg


def measure(video):
    ecg = visual_ecg.extract_visual_ecg(video, fps=4)
    s = ecg["_series"]
    rms = np.array(s["audio_rms_db"])
    peak = np.flatnonzero(np.diff(rms, prepend=rms[0]) > 6)
    active = (np.array(s["macro_motion"]) > .025) | (np.array(s["active_grid_ratio"]) >= .25)
    n = len(rms)
    # Shift existing peak indices only, avoid creating a new amplitude jump at wrap.
    valid = np.array([any(active[max(i-1,0):i+3]) for i in range(n)])
    hits = [int(valid[(peak + d) % n].sum()) for d in range(n)]
    original = hits[0] / len(peak) if len(peak) else .5
    assert round(original, 3) == ecg["metrics"]["av_beat_coupling"]
    other = hits[1:]
    return dict(ecg=ecg['visual_ecg_score'], bins=n, audio_rises=len(peak),
                rise_indices=peak.tolist(), motion_bins=int(active.sum()),
                eligible_bins=int(valid.sum()), hits=hits[0],
                coupling=round(original, 4),
                shifted_mean=round(statistics.mean(other)/len(peak),4) if len(peak) else None,
                shifted_equal_or_better=sum(v >= hits[0] for v in other) if len(peak) else None,
                shifts=len(other), hits_by_shift_including_zero=hits)


def mono(file):
    b = subprocess.check_output([visual_ecg.FF, "-v", "error", "-threads", "1", "-i",
                                 str(file), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"])
    return np.frombuffer(b, dtype="<f4").astype(float)


def common_audio():
    preview = mono(FOUR / "out/b004_comic_c_preview.mp4")
    wav = mono(FOUR / "audio/mix_v1_r2/b004_master_audio.wav")
    n = min(len(preview), len(wav))
    return round(float(np.corrcoef(preview[:n], wav[:n])[0, 1]), 5)


def schedule():
    source = json.loads((FOUR / "audio/physics_events_r2.json").read_text())
    events = [e["t"] for e in source["events"] if e["type"] == "brick_shatter"]
    frame_rate = source["fps"]
    ts = (SRC / "physicsEvents.ts").read_text()
    ts_times = json.loads(re.search(r"SHATTER_TIMES: number\[\] = (\[.*?\]);", ts)[1])
    assert ts_times == events + [next(e["t"] for e in source["events"] if e["type"]=="final_clear")]
    mix = (FOUR/"scripts/mix_b004_audio.py").read_text()
    gap = float(re.search(r'brick_shatter" and et - last_shatter_t > ([0-9.]+):',mix)[1])
    def accepted(minimum):
        kept=[]
        for t in events:
            if not kept or t-kept[-1]>minimum:
                kept.append(t)
        return kept
    cues = accepted(gap)
    shot = (SRC / "shots/Shot05MangaSplit.tsx").read_text()
    start = float(re.search(r"const dt = t - ([0-9.]+);",shot)[1])
    stride, offset = map(float,re.search(r"const alive = dt < col \* ([0-9.]+) \+ ([0-9.]+);",shot).groups())
    cols = json.loads(re.search(r"(\[[\d, ]+\]).map\(\(col\) =>",shot)[1])
    assert 't < 12.65625' in (SRC/'B004ComicC.tsx').read_text()
    disappear = [math.ceil((start + c*stride + offset) * frame_rate) for c in cols]
    assert max(disappear)/frame_rate < 12.65625
    def compare(frames):
        rows = []
        for f in frames:
            t = f/frame_rate
            near = min((x for x in cues if start <= x < 12.65625), key=lambda x: abs(t-x))
            rows.append(dict(frame=f, seconds=round(t,5), closest_cue=near,
                             disappearance_minus_cue_ms=round((t-near)*1000,2)))
        return rows
    old = compare(disappear)
    # Counterfactual, traverse cues and bricks in order, with distinct cues.
    assigned = []
    for f in disappear:
        near = min((x for x in cues if start <= x < 12.65625 and (not assigned or x>assigned[-1])),
                   key=lambda x: abs(f/frame_rate-x))
        assigned.append(near)
    new = compare([round(x*frame_rate) for x in assigned])
    assert [r['closest_cue'] for r in new] == assigned
    return dict(fps=frame_rate,ts_shatter_times=len(ts_times),brick_shatters=len(events),
                min_gap_ms=round(1000*gap),accepted=len(cues),remaining_by_gap_ms={
                ms:len(accepted(ms/1000)) for ms in (0,30,50,65,80,100,120,140,160)},
                gaps_with_identical_schedule_ms=[ms for ms in (30,50,65,80,100,120,140,160) if accepted(ms/1000)==cues],
                difference_65_to_100_ms={
                    "only_at_65_sec": sorted(set(cues) - set(accepted(.100))),
                    "only_at_100_sec": sorted(set(accepted(.100)) - set(cues))},
                actual=old, counterfactual_frames=new,
                within_one_frame={name:sum(abs(r["disappearance_minus_cue_ms"])<=1000/frame_rate for r in rows)
                                  for name,rows in (("actual",old),("counterfactual",new))})


if __name__ == "__main__":
    videos = [*sorted(VIBE.glob("b003-*/out/*preview.mp4")), *sorted(FOUR.glob("out/*preview.mp4"))]
    report = dict(previews={v.stem:measure(v) for v in videos},
                  comic_preview_r2_pcm_pearson=common_audio(), comic_schedule=schedule())
    (HERE/"result.json").write_text(json.dumps(report, indent=2)+"\n")
    for v in report["previews"].values():
        del v["hits_by_shift_including_zero"]
    print(json.dumps(report,indent=2))
