"""Build recipe-driven audio + timeline for 011-threejs-sandbox (Cluster #4)."""
import json
import os
import subprocess
import sys

LIB_DIR = os.path.expanduser("~/assistant-home/work/ai-video/_lib")
sys.path.insert(0, LIB_DIR)
import build_proto_audio as BPA  # noqa: E402

N_DOM = 18
T_LAUNCH = 0.35
T_BALL_HIT = 2.35
T_TOWER_HIT = 10.65


def domino_hit_t(i: int) -> float:
    return T_BALL_HIT + i * 0.485


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    recipe = json.load(open(os.path.join(proj, "recipe.json"), encoding="utf-8"))
    audio_cfg = BPA.audio_cfg_from_recipe(recipe)
    audio_cfg["bgm_gain_db"] = -23.0
    audio_cfg["bpm"] = 124.0

    dur_total = 16.5
    _, dur_total, cues, _ = BPA.build_voice_and_align(proj, [], [], target_dur=dur_total)

    segments = [
        {"id": "launch", "t": 0.0, "scene": "launch", "label": "01 / 钢球加速 · 弹道释放"},
        {"id": "cascade", "t": T_BALL_HIT, "scene": "cascade", "label": "02 / 18 块刚体多米诺 · 连锁传导"},
        {"id": "collapse", "t": T_TOWER_HIT, "scene": "collapse", "label": "03 / 能量聚顶 · 塔体结构坍塌"},
    ]

    sfx_events = [
        {"kind": "cannon_thump", "t": T_LAUNCH, "gain_db": -6.0, "pan": -0.35},
        {"kind": "cannon_thump", "t": T_BALL_HIT, "gain_db": -3.5, "pan": -0.25},
    ]
    for i in range(N_DOM):
        u = i / (N_DOM - 1)
        sfx_events.append({
            "kind": "domino_clack",
            "t": round(domino_hit_t(i), 3),
            "gain_db": -7.5,
            "pan": round(-0.3 + u * 0.6, 2),
            "pitch": round(0.88 + u * 0.45, 3),
        })

    sfx_events.append({"kind": "shatter_crash", "t": T_TOWER_HIT, "gain_db": -2.5, "pan": 0.15})
    for k, dt_b in enumerate((0.46, 0.92, 1.38, 1.85, 2.32)):
        sfx_events.append({
            "kind": "domino_clack",
            "t": round(T_TOWER_HIT + dt_b, 3),
            "gain_db": -9.5 - k * 0.9,
            "pan": round(((k % 3) - 1) * 0.3, 2),
            "pitch": 0.68 + (k % 3) * 0.16,
        })

    beats = [
        {"t": T_LAUNCH, "kind": "accent", "strength": 1.2},
        {"t": T_BALL_HIT, "kind": "accent", "strength": 1.4},
        {"t": T_TOWER_HIT, "kind": "accent", "strength": 1.5},
    ]

    os.makedirs(os.path.join(proj, "audio"), exist_ok=True)
    os.makedirs(os.path.join(proj, "public"), exist_ok=True)
    mix_audio = os.path.join(proj, "audio", "mix_011.wav")
    pub_audio = os.path.join(proj, "public", "mix_011.wav")
    BPA.synthesize_mix(None, dur_total, segments, beats, mix_audio, seed=11, audio_cfg=audio_cfg, sfx_events=sfx_events)
    subprocess.run(["cp", "-f", mix_audio, pub_audio], check=True)

    timeline = {
        "id": "011-threejs-sandbox",
        "title": recipe["topic"],
        "stageMode": "threejs_sandbox",
        "subtitleMode": "none",
        "fps": 30,
        "width": 1920,
        "height": 1080,
        "durationSec": dur_total,
        "audioFile": "mix_011.wav",
        "hasAudio": True,
        "segments": segments,
        "beats": beats,
        "cues": cues,
    }
    with open(os.path.join(proj, "src", "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print(f"Built 011 timeline ({dur_total}s) with {len(sfx_events)} physical foley events")


if __name__ == "__main__":
    main()
