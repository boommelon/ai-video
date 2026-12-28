"""Build audio master + Director DSL JSON for 008-air-5s prototype."""
import json
import os
import subprocess
import sys

LIB_DIR = os.path.expanduser("~/assistant-home/work/ai-video/_lib")
sys.path.insert(0, LIB_DIR)
import build_proto_audio as BPA  # noqa: E402

CHUNKS = [
    ("01_hook", "如果地球的空气瞬间消失五秒，别以为只是憋口气。第一秒，正午的天空就会直接变成漆黑！", 0.25),
    ("02_boil", "气压骤然归零，耳膜瞬间剧痛，整片海洋的表层当场沸腾！", 1.05),
    ("03_lift", "平时透明到像不存在的空气，其实正以每平米十吨的重量，安静托住你。", 0.45),
]

CUE_SPECS = [
    ("如果地球的空气瞬间消失五秒", "如果地球空气瞬间消失 5 秒", ["空气", "消失 5 秒"]),
    ("别以为只是憋口气", "别以为只是憋一口气！", ["憋一口气"]),
    ("第一秒正午的天空就会直接变成漆黑", "第 1 秒 · 正午天空瞬间变成漆黑！", ["第 1 秒", "变成漆黑"]),
    ("气压骤然归零耳膜瞬间剧痛", "101.3 kPa → 0 · 耳膜瞬间剧痛", ["101.3 kPa → 0", "剧痛"]),
    ("整片海洋的表层当场沸腾", "失去气压 · 整片海洋表层当场沸腾！", ["海洋表层", "当场沸腾"]),
    ("平时透明到像不存在的空气", "平时透明到像不存在的空气", ["透明", "不存在"]),
    ("其实正以每平米十吨的重量安静托住你", "其实正以每平米 10 吨的重量托住你", ["每平米 10 吨", "托住你"]),
]


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    voice_out, dur_total, cues, find_t = BPA.build_voice_and_align(proj, CHUNKS, CUE_SPECS)

    t_doubt = find_t("只是憋口气", 2.5)
    t_black = find_t("第一秒正午的天空", 3.5)
    t_boil = find_t("气压骤然归零", 8.5)
    t_lift = find_t("平时透明到像不存在", 14.2)

    segments = [
        {"id": "blue_sky", "t": 0.0, "scene": "blue_sky", "nStart": 101.3, "nHold": 101.3, "nEnd": 101.3, "holdFrac": 0.8,
         "label": "标准大气压 · 瑞利散射", "palette": {"colorA": "#082F49", "colorB": "#0284C7", "accent": "#38BDF8", "gridScale": 3.8}},
        {"id": "snap_shock", "t": t_doubt, "scene": "snap_shock", "nStart": 101.3, "nHold": 42.0, "nEnd": 12.0, "holdFrac": 0.4,
         "label": "气压警报 · 倒计时启动", "palette": {"colorA": "#1E1B4B", "colorB": "#7C2D12", "accent": "#FBBF24", "gridScale": 5.4}},
        {"id": "black_sky", "t": t_black, "scene": "black_sky", "nStart": 12.0, "nHold": 0.0, "nEnd": 0.0, "holdFrac": 0.25,
         "label": "瑞利散射归零 · 正午现星空", "palette": {"colorA": "#020617", "colorB": "#0B132B", "accent": "#FBBF24", "gridScale": 2.4}},
        {"id": "ocean_boil", "t": t_boil, "scene": "ocean_boil", "nStart": 0.0, "nHold": 0.0, "nEnd": 0.0, "holdFrac": 0.7,
         "label": "真空沸腾 · 水分子暴走", "palette": {"colorA": "#0C4A6E", "colorB": "#0F766E", "accent": "#22D3EE", "gridScale": 6.4}},
        {"id": "air_lift", "t": t_lift, "scene": "air_lift", "nStart": 0.0, "nHold": 101.3, "nEnd": 101.3, "holdFrac": 0.45,
         "label": "大气回流 · 10 吨/㎡ 托举", "palette": {"colorA": "#0B1120", "colorB": "#1D4ED8", "accent": "#FDE047", "gridScale": 4.2}},
    ]

    beats = [
        {"t": 0.06, "kind": "accent", "strength": 1.4},
        {"t": t_doubt, "kind": "cut", "strength": 1.35},
        {"t": t_black, "kind": "accent", "strength": 1.5},
        {"t": t_boil, "kind": "accent", "strength": 1.45},
        {"t": find_t("整片海洋", t_boil + 2.1), "kind": "step", "strength": 1.25},
        {"t": t_lift, "kind": "accent", "strength": 1.4},
    ]

    mix_audio = os.path.join(proj, "audio", "mix_008.wav")
    pub_audio = os.path.join(proj, "public", "mix_008.wav")
    BPA.synthesize_mix(voice_out, dur_total, segments, beats, mix_audio, seed=8, chord_mode="tension")
    subprocess.run(["cp", "-f", mix_audio, pub_audio], check=True)

    timeline = {
        "id": "008-air-5s",
        "title": "如果地球的空气瞬间消失 5 秒，世界会怎样？",
        "fps": 30,
        "durationSec": dur_total,
        "audioFile": "mix_008.wav",
        "hasAudio": True,
        "segments": segments,
        "beats": beats,
        "cues": cues,
        "outroQuote": {
            "t0": round(t_lift + 1.1, 3),
            "headline": "看不见的空气",
            "subline": "正以每平米 10 吨托住你",
        },
    }
    tl_path = os.path.join(proj, "src", "timeline.json")
    json.dump(timeline, open(tl_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Wrote 008 timeline ->", tl_path, "dur=", dur_total)


if __name__ == "__main__":
    main()
