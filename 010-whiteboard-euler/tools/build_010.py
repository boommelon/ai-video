"""Build recipe-driven audio + timeline for 010-whiteboard-euler (Cluster #16)."""
import json
import os
import subprocess
import sys

LIB_DIR = os.path.expanduser("~/assistant-home/work/ai-video/_lib")
sys.path.insert(0, LIB_DIR)
import build_proto_audio as BPA  # noqa: E402

CHUNKS = [
    ("01_hook", "大家背过欧拉公式，却很少想过，为什么自然常数和虚数单位相遇，旋转半圈刚好停在负一？", 0.55),
    ("02_rotate", "秘诀就在乘法里。实数相乘只会拉伸长度，而每乘一次虚数，方向就逆时针旋转九十度。", 0.62),
    ("03_step", "当指数是微小的角度增量，复平面上的箭头，每一步都沿着圆周切线拐弯，半径永远锁死为一。", 0.72),
    ("04_pi", "走完半圆弧度，终点稳稳落在负一；加上一，恰好回到原点零。", 0.48),
]

CUE_SPECS = [
    ("大家背过欧拉公式却很少想过", "大家背过欧拉公式，却很少想过", ["欧拉公式"]),
    ("为什么自然常数和虚数单位相遇旋转半圈刚好停在负一", "为什么 e 与 i 相遇，旋转半圈刚好停在 -1？", ["e 与 i", "-1"]),
    ("秘诀就在乘法里", "秘诀其实就藏在乘法里", ["乘法"]),
    ("实数相乘只会拉伸长度", "实数相乘只会把线段拉长", ["拉伸"]),
    ("而每乘一次虚数方向就逆时针旋转九十度", "而每乘一次 i，方向就逆时针旋转 90°", ["旋转 90°"]),
    ("当指数是微小的角度增量", "当指数是微小的角度增量 i·dθ", ["i·dθ"]),
    ("复平面上的箭头每一步都沿着圆周切线拐弯", "复平面箭头每步沿圆周切线拐弯", ["切线拐弯"]),
    ("半径永远锁死为一", "半径永远锁死为 r = 1", ["r = 1"]),
    ("走完半圆弧度终点稳稳落在负一", "走完 π 弧度半圈，终点稳稳落在 -1", ["π 弧度", "-1"]),
    ("加上一恰好回到原点零", "再加 1，恰好回到原点 0", ["原点 0"]),
]


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    recipe = json.load(open(os.path.join(proj, "recipe.json"), encoding="utf-8"))
    audio_cfg = BPA.audio_cfg_from_recipe(recipe)
    # Cluster #16 bucket: a_voice_snr_proxy [17.916, 23.907] dB
    audio_cfg["bgm_gain_db"] = -21.5
    audio_cfg["duck_depth"] = 0.68
    audio_cfg["bpm"] = 98.0

    voice_out, dur_total, cues, find_t = BPA.build_voice_and_align(
        proj, CHUNKS, CUE_SPECS, pause_policy=audio_cfg["pause_policy"]
    )

    t_rot = find_t("秘诀就在乘法里", 9.6)
    t_step = find_t("当指数是微小的", 18.8)
    t_pi = find_t("走完半圆弧度", 27.6)

    segments = [
        {"id": "hook_eq", "t": 0.0, "scene": "hook_eq", "label": "① 悬念方程"},
        {"id": "rot_90", "t": t_rot, "scene": "rot_90", "label": "② 乘 i 旋转 90°"},
        {"id": "unit_arc", "t": t_step, "scene": "unit_arc", "label": "③ 切线微拐 · 单位圆"},
        {"id": "proof_zero", "t": t_pi, "scene": "proof_zero", "label": "④ 半圈落定 -1"},
    ]

    sfx_events = [
        {"kind": "chalk_pen", "t": 0.45, "gain_db": -22.0},
        {"kind": "chalk_pen", "t": round(t_rot + 0.5, 3), "gain_db": -21.0},
        {"kind": "chalk_pen", "t": round(t_step + 0.5, 3), "gain_db": -21.0},
        {"kind": "chime", "t": round(t_pi + 0.4, 3), "gain_db": -20.0, "freq": 1046.5},
    ]

    os.makedirs(os.path.join(proj, "public"), exist_ok=True)
    mix_audio = os.path.join(proj, "audio", "mix_010.wav")
    pub_audio = os.path.join(proj, "public", "mix_010.wav")
    ace_bgm = os.path.join(proj, "audio", "bgm_ace.wav")
    BPA.synthesize_mix(
        voice_out, dur_total, segments, [], mix_audio, seed=10, audio_cfg=audio_cfg,
        sfx_events=sfx_events, bgm_wav=ace_bgm if os.path.exists(ace_bgm) else None,
    )
    subprocess.run(["cp", "-f", mix_audio, pub_audio], check=True)

    timeline = {
        "id": "010-whiteboard-euler",
        "title": recipe["topic"],
        "stageMode": "whiteboard",
        "subtitleMode": "minimal_ink",
        "fps": 30,
        "width": 1920,
        "height": 1080,
        "durationSec": dur_total,
        "audioFile": "mix_010.wav",
        "hasAudio": True,
        "segments": segments,
        "beats": [],
        "cues": cues,
    }
    with open(os.path.join(proj, "src", "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print(f"Built 010 timeline ({dur_total}s)")


if __name__ == "__main__":
    main()
