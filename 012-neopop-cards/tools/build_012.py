"""Build recipe-driven audio + timeline for 012-neopop-cards (Cluster #19)."""
import json
import os
import subprocess
import sys

LIB_DIR = os.path.expanduser("~/assistant-home/work/ai-video/_lib")
sys.path.insert(0, LIB_DIR)
import build_proto_audio as BPA  # noqa: E402

CHUNKS = [
    ("01_pain", "做科普视频，最怕的不是写代码，而是每条片子都长得一模一样。", 0.28),
    ("02_route", "现在先过流派路由器，按选题和近五期记录，自动挑出不撞车的新配方。", 0.28),
    ("03_stage", "底座拆掉写死的深色界面和固定鼓点，白板、沙盒、新波普卡片一套原语直出。", 0.28),
    ("04_audit", "最后用分桶质检卡住所属流派的区间，风格百变还不翻车。", 0.36),
]

CUE_SPECS = [
    ("做科普视频最怕的不是写代码", "AI 科普最怕的不是写代码", ["不是写代码"]),
    ("而是每条片子都长得一模一样", "而是每条片子长得一模一样", ["一模一样"]),
    ("现在先过流派路由器", "现在先过 Style Atlas 路由器", ["Style Atlas"]),
    ("按选题和近五期记录自动挑出不撞车的新配方", "按选题+近5期记录，挑出不撞车配方", ["不撞车"]),
    ("底座拆掉写死的深色界面和固定鼓点", "拆掉写死的 TelemetryHud 与 128 BPM", ["TelemetryHud", "128 BPM"]),
    ("白板沙盒新波普卡片一套原语直出", "白板、沙盒、新波普卡片一套直出", ["一套直出"]),
    ("最后用分桶质检卡住所属流派的区间", "最后用 audit_v3 卡住 P10~P90 区间", ["audit_v3", "P10~P90"]),
    ("风格百变还不翻车", "风格百变还不翻车！", ["风格百变"]),
]


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    recipe = json.load(open(os.path.join(proj, "recipe.json"), encoding="utf-8"))
    audio_cfg = BPA.audio_cfg_from_recipe(recipe)
    # Cluster #19 bucket: a_bpm [67.7, 104.0], a_voice_snr_proxy [10.9, 16.0] dB
    audio_cfg["bpm"] = 84.0
    audio_cfg["bgm_gain_db"] = -23.5
    audio_cfg["duck_depth"] = 0.72

    voice_out, dur_total, cues, find_t = BPA.build_voice_and_align(
        proj, CHUNKS, CUE_SPECS, pause_policy=audio_cfg["pause_policy"]
    )

    t_route = find_t("现在先过流派路由器", 6.2)
    t_stage = find_t("底座拆掉写死的", 12.6)
    t_audit = find_t("最后用分桶质检", 19.2)

    segments = [
        {"id": "pain_lock", "t": 0.0, "scene": "pain_lock", "label": "01 / 痛点破题"},
        {"id": "router_atlas", "t": t_route, "scene": "router_atlas", "label": "02 / 选题×流派路由"},
        {"id": "stage_decouple", "t": t_stage, "scene": "stage_decouple", "label": "03 / 底座去耦合"},
        {"id": "audit_bucket", "t": t_audit, "scene": "audit_bucket", "label": "04 / 分桶验收"},
    ]

    sfx_events = [
        {"kind": "ui_pop", "t": 0.08, "gain_db": -9.5, "freq": 720.0},
        {"kind": "ui_click", "t": 1.4, "gain_db": -11.0},
        {"kind": "ui_pop", "t": round(t_route, 3), "gain_db": -9.0, "freq": 780.0},
        {"kind": "ui_click", "t": round(t_route + 1.4, 3), "gain_db": -11.0},
        {"kind": "ui_pop", "t": round(t_stage, 3), "gain_db": -9.0, "freq": 840.0},
        {"kind": "ui_click", "t": round(t_stage + 1.4, 3), "gain_db": -11.0},
        {"kind": "ui_pop", "t": round(t_audit, 3), "gain_db": -9.0, "freq": 920.0},
        {"kind": "chime", "t": round(t_audit + 1.4, 3), "gain_db": -10.5, "freq": 1174.66},
    ]

    os.makedirs(os.path.join(proj, "public"), exist_ok=True)
    mix_audio = os.path.join(proj, "audio", "mix_012.wav")
    pub_audio = os.path.join(proj, "public", "mix_012.wav")
    # Use clean recipe-driven 84 BPM marimba neopop_groove so detected BPM matches Cluster #19 [67.7, 104.0]
    BPA.synthesize_mix(
        voice_out, dur_total, segments, [], mix_audio, seed=12, audio_cfg=audio_cfg,
        sfx_events=sfx_events, bgm_wav=None,
    )
    subprocess.run(["cp", "-f", mix_audio, pub_audio], check=True)

    timeline = {
        "id": "012-neopop-cards",
        "title": recipe["topic"],
        "stageMode": "neopop_cards",
        "subtitleMode": "capsule_pill",
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "durationSec": dur_total,
        "audioFile": "mix_012.wav",
        "hasAudio": True,
        "segments": segments,
        "beats": [],
        "cues": cues,
    }
    with open(os.path.join(proj, "src", "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print(f"Built 012 timeline ({dur_total}s)")


if __name__ == "__main__":
    main()
