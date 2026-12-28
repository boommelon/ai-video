"""Build audio master + Director DSL JSON for 009-kuramoto-sync prototype."""
import json
import os
import subprocess
import sys

LIB_DIR = os.path.expanduser("~/assistant-home/work/ai-video/_lib")
sys.path.insert(0, LIB_DIR)
import build_proto_audio as BPA  # noqa: E402

CHUNKS = [
    ("01_hook", "没有总指挥发号施令，几千个混乱粒子为什么会在同一秒突然彻底同频？", 0.25),
    ("02_phase", "其实只要局部相互影响，一旦耦合强度跨过临界点，整片混沌就会瞬间锁死成完美同步！", 1.05),
    ("03_life", "从萤火虫到心肌细胞，最高级的秩序，从来不需要任何指挥官。", 0.45),
]

CUE_SPECS = [
    ("没有总指挥发号施令", "没有总指挥发号施令", ["总指挥"]),
    ("几千个混乱粒子为什么会在同一秒突然彻底同频", "1,000 颗粒子，为何瞬间彻底同频？", ["混乱", "彻底同频"]),
    ("其实只要局部相互影响", "其实只需局部传递微弱信号", ["局部", "微弱信号"]),
    ("一旦耦合强度跨过临界点", "当耦合强度 K 跨过临界点 Kc", ["耦合强度 K", "临界点 Kc"]),
    ("整片混沌就会瞬间锁死成完美同步", "整片混沌，瞬间锁死成完美同步！", ["混沌", "完美同步"]),
    ("从萤火虫到心肌细胞", "从夏夜萤火虫，到你的心肌细胞", ["萤火虫", "心肌细胞"]),
    ("最高级的秩序从来不需要任何指挥官", "最高级的秩序，从不需要任何指挥官", ["秩序", "指挥官"]),
]


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    voice_out, dur_total, cues, find_t = BPA.build_voice_and_align(proj, CHUNKS, CUE_SPECS)

    t_why = find_t("几千个混乱粒子", 1.5)
    t_couple = find_t("其实只要局部", 5.0)
    t_crit = find_t("跨过临界点", 7.6)
    t_lock = find_t("整片混沌就会", 8.6)
    t_life = find_t("从萤火虫到心肌细胞", 12.8)

    segments = [
        {"id": "chaos_wide", "t": 0.0, "scene": "chaos_wide", "nStart": 0.04, "nHold": 0.05, "nEnd": 0.06, "holdFrac": 0.6,
         "label": "随机相位 · 无序混沌", "palette": {"colorA": "#0F172A", "colorB": "#1E1B4B", "accent": "#38BDF8", "gridScale": 4.0}},
        {"id": "chaos_zoom", "t": t_why, "scene": "chaos_zoom", "nStart": 0.06, "nHold": 0.09, "nEnd": 0.14, "holdFrac": 0.5,
         "label": "独立频率 ωᵢ · 零指挥官", "palette": {"colorA": "#0F172A", "colorB": "#1E3A8A", "accent": "#38BDF8", "gridScale": 5.2}},
        {"id": "coupling_rise", "t": t_couple, "scene": "coupling_rise", "nStart": 0.14, "nHold": 0.48, "nEnd": 0.62, "holdFrac": 0.55,
         "label": "局部信号传递 · 耦合增强", "palette": {"colorA": "#064E3B", "colorB": "#0F766E", "accent": "#34D399", "gridScale": 6.4}},
        {"id": "critical_tip", "t": t_crit, "scene": "coupling_rise", "nStart": 0.62, "nHold": 0.74, "nEnd": 0.80, "holdFrac": 0.35,
         "label": "K > Kc · 临界相变瞬间", "palette": {"colorA": "#3B0764", "colorB": "#9D174D", "accent": "#F472B6", "gridScale": 7.8}},
        {"id": "phase_lock", "t": t_lock, "scene": "phase_lock", "nStart": 0.80, "nHold": 0.97, "nEnd": 0.99, "holdFrac": 0.4,
         "label": "相变锁死 · 100% 同步共振", "palette": {"colorA": "#1E1B4B", "colorB": "#B45309", "accent": "#FBBF24", "gridScale": 7.4}},
        {"id": "emergence", "t": t_life, "scene": "emergence", "nStart": 0.99, "nHold": 0.99, "nEnd": 1.00, "holdFrac": 0.7,
         "label": "群体涌现 · Kuramoto 秩序", "palette": {"colorA": "#0B1120", "colorB": "#92400E", "accent": "#FDE047", "gridScale": 4.2}},
    ]

    beats = [
        {"t": 0.06, "kind": "accent", "strength": 1.4},
        {"t": t_why, "kind": "cut", "strength": 1.35},
        {"t": t_couple, "kind": "accent", "strength": 1.45},
        {"t": t_crit, "kind": "cut", "strength": 1.4},
        {"t": t_lock, "kind": "accent", "strength": 1.5},
        {"t": t_life, "kind": "cut", "strength": 1.35},
    ]

    mix_audio = os.path.join(proj, "audio", "mix_009.wav")
    pub_audio = os.path.join(proj, "public", "mix_009.wav")
    BPA.synthesize_mix(voice_out, dur_total, segments, beats, mix_audio, seed=9, chord_mode="minor_to_major")
    subprocess.run(["cp", "-f", mix_audio, pub_audio], check=True)

    timeline = {
        "id": "009-kuramoto-sync",
        "title": "没有指挥官，几千个粒子为什么会突然彻底同频？",
        "fps": 30,
        "durationSec": dur_total,
        "audioFile": "mix_009.wav",
        "hasAudio": True,
        "segments": segments,
        "beats": beats,
        "cues": cues,
        "outroQuote": {
            "t0": round(t_life + 0.9, 3),
            "headline": "最高级的秩序",
            "subline": "从来不需要任何指挥官",
        },
    }
    tl_path = os.path.join(proj, "src", "timeline.json")
    json.dump(timeline, open(tl_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Wrote 009 timeline ->", tl_path, "dur=", dur_total)


if __name__ == "__main__":
    main()
