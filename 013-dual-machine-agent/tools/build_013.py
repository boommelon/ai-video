"""Build CosyVoice3 + align_zh + -14 LUFS master audio and locked timeline.json for 013-dual-machine-agent."""
import json
import os
import subprocess
import sys
import wave
import numpy as np

LIB_DIR = os.path.expanduser("~/assistant-home/work/ai-video/_lib")
sys.path.insert(0, LIB_DIR)
import build_proto_audio as BPA  # noqa: E402

CHUNKS = [
    ("01_pain", "为什么别人的AI像二十四小时数字员工，你的AI却离开人就停工？电脑一锁屏就断联，出门在外连家里的显卡都调不动。", 0.34),
    ("02_proof", "看我现在的做法，人在外面用手机发句话，海外云机立刻接单，顺着加密隧道直接唤醒家里电脑，远程调显卡、控浏览器，干完活还主动发消息叫我。", 0.36),
    ("03_cost", "包月租高配显卡云服务器动辄上千，纯靠家里电脑又没法二十四小时随时响应。最划算的解法，其实是把云端大脑和本地肌肉彻底拆开。", 0.36),
    ("04_arch", "第一步，几十块轻量云机当全天候大脑；第二步，用虚拟局域网配密钥安全穿透回家，零公网端口暴露，直接把重活甩给家里的三零六零显卡和本地拟人浏览器执行。", 0.36),
    ("05_showcase", "现在它每两小时自动巡逻筛机会、发邮件盯回信，还能零成本在本地跑满血配音配乐。甚至你现在看到的这条视频，都是这套双机管线自己渲染出来的！", 0.38),
    ("06_cta", "几十块云机盘活家里闲置电脑，比硬租算力省下九成。整套双机架构和避坑清单放评论区了，想要同款二十四小时AI员工环境，也可以找我交流。", 0.70),
]

CUE_SPECS = [
    ("为什么别人的AI像二十四小时数字员工你的AI却离开人就停工", "为什么别人的 AI 像 24 小时数字员工，你的 AI 却离开人就停工？", ["24 小时数字员工", "离开人就停工"]),
    ("电脑一锁屏就断联出门在外连家里的显卡都调不动", "电脑一锁屏就断联，出门在外连家里的显卡都调不动。", ["锁屏就断联", "家里的显卡"]),
    ("看我现在的做法人在外面用手机发句话海外云机立刻接单顺着加密隧道直接唤醒家里电脑", "看我现在的做法：人在外面用手机发句话，海外云机立刻接单，顺着加密隧道直接唤醒家里电脑", ["手机发句话", "加密隧道", "唤醒家里电脑"]),
    ("远程调显卡控浏览器干完活还主动发消息叫我", "远程调显卡、控浏览器，干完活还主动发消息叫我。", ["调显卡", "控浏览器", "主动发消息"]),
    ("包月租高配显卡云服务器动辄上千纯靠家里电脑又没法二十四小时随时响应", "包月租高配 GPU 云服务器动辄上千，纯靠家里电脑又没法 24 小时随时响应", ["GPU 云服务器", "24 小时"]),
    ("最划算的解法其实是把云端大脑和本地肌肉彻底拆开", "最划算的解法，其实是把「云端大脑」和「本地肌肉」彻底拆开。", ["「云端大脑」", "「本地肌肉」"]),
    ("第一步几十块轻量云机当全天候大脑第二步用虚拟局域网配密钥安全穿透回家", "第一步：几十块轻量云机当全天候大脑；第二步：Tailscale 配密钥安全穿透回家", ["轻量云机", "Tailscale", "安全穿透"]),
    ("零公网端口暴露直接把重活甩给家里的三零六零显卡和本地拟人浏览器执行", "零公网端口暴露，直接把重活甩给家里的 RTX 3060 显卡和本地拟人浏览器执行。", ["零公网端口暴露", "RTX 3060", "拟人浏览器"]),
    ("现在它每两小时自动巡逻筛机会发邮件盯回信还能零成本在本地跑满血配音配乐", "现在它每两小时自动巡逻筛机会、发邮件盯回信，还能零成本在本地跑满血配音配乐", ["每两小时自动巡逻", "零成本", "满血配音配乐"]),
    ("甚至你现在看到的这条视频都是这套双机管线自己渲染出来的", "甚至你现在看到的这条视频，都是这套双机管线自己渲染出来的！", ["这条视频", "自己渲染出来的"]),
    ("几十块云机盘活家里闲置电脑比硬租算力省下九成", "几十块云机盘活家里闲置电脑，比硬租算力省下九成。", ["盘活家里闲置电脑", "省下九成"]),
    ("整套双机架构和避坑清单放评论区了想要同款二十四小时AI员工环境也可以找我交流", "整套双机架构和避坑清单放评论区了，想要同款 24h AI 员工环境也可以找我交流。", ["双机架构和避坑清单", "24h AI 员工环境"]),
]


def synth_apple_tech_bgm(out_path: str, dur_s: float, bpm: float = 104.0):
    """Synthesize clean, non-fatiguing Apple/Linear modern tech pulse stereo WAV."""
    sr = 48000
    n = int(round((dur_s + 1.0) * sr))
    L = np.zeros(n, dtype=np.float64)
    R = np.zeros(n, dtype=np.float64)

    def add_note(start_s: float, freq: float, d_s: float, amp: float, pan: float = 0.0):
        i0 = int(start_s * sr)
        ln = int(d_s * sr)
        if i0 >= n or i0 < 0:
            return
        ln = min(ln, n - i0)
        lt = np.arange(ln) / sr
        env = np.exp(-lt * 5.8) * (1.0 - np.exp(-lt * 160.0))
        sig = (np.sin(2 * np.pi * freq * lt) + 0.24 * np.sin(2 * np.pi * freq * 2 * lt)) * env * amp
        L[i0 : i0 + ln] += sig * np.sqrt(0.5 * (1.0 - pan))
        R[i0 : i0 + ln] += sig * np.sqrt(0.5 * (1.0 + pan))

    def add_soft_kick(start_s: float, amp: float = 0.22):
        i0 = int(start_s * sr)
        ln = min(int(0.20 * sr), n - i0)
        if ln <= 0:
            return
        lt = np.arange(ln) / sr
        freq = 48.0 + 96.0 * np.exp(-lt * 34.0)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        sig = np.sin(phase) * np.exp(-lt * 15.0) * amp
        L[i0 : i0 + ln] += sig
        R[i0 : i0 + ln] += sig

    beat = 60.0 / bpm
    chords = [
        (261.63, 329.63, 392.00, 493.88),  # Cmaj7
        (220.00, 261.63, 329.63, 392.00),  # Am7
        (174.61, 220.00, 261.63, 349.23),  # Fmaj7
        (196.00, 246.94, 293.66, 392.00),  # G6
    ]
    b_idx = 0
    cur = 0.0
    while cur < dur_s + 0.5:
        add_soft_kick(cur, 0.22 if b_idx % 2 == 0 else 0.13)
        chord = chords[(b_idx // 4) % len(chords)]
        # Warm low pad root on bar start
        if b_idx % 4 == 0:
            add_note(cur, chord[0] * 0.5, beat * 3.8, 0.14, pan=0.0)
        arp_f = chord[b_idx % len(chord)] * 2.0
        add_note(cur, arp_f, 0.32, 0.075, pan=0.22 if b_idx % 2 else -0.22)
        if b_idx % 2 == 1:
            add_note(cur + beat * 0.5, chord[(b_idx + 1) % len(chord)] * 2.0, 0.22, 0.05, pan=-0.18)
        cur += beat
        b_idx += 1

    peak = max(np.max(np.abs(L)), np.max(np.abs(R)), 1e-6)
    gain = 0.72 / peak
    stereo = np.stack([L * gain, R * gain], axis=-1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main():
    proj = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pause_policy = {
        "mode": "adaptive",
        "min_gap": 0.04,
        "long_gap_threshold": 0.42,
        "long_gap_scale": 0.65,
        "max_gap": 0.34,
    }
    voice_out, dur_total, cues, find_t = BPA.build_voice_and_align(
        proj, CHUNKS, CUE_SPECS, pause_policy=pause_policy, lead_in_sec=0.12
    )

    t_s2 = find_t("看我现在的做法", 8.5)
    t_s3 = find_t("包月租高配显卡云服务器", 19.5)
    t_s4 = find_t("第一步几十块轻量云机", 30.5)
    t_s5 = find_t("现在它每两小时自动巡逻", 48.0)
    t_s6 = find_t("几十块云机盘活家里闲置电脑", 60.5)

    # Pull transition cut slightly before the first word of each new shot (~0.10s lead)
    def lead(ts):
        return round(max(0.0, ts - 0.10), 3)

    s2_t, s3_t, s4_t, s5_t, s6_t = lead(t_s2), lead(t_s3), lead(t_s4), lead(t_s5), lead(t_s6)

    segments = [
        {"id": "s1_pain", "t": 0.0, "scene": "shot1_pain_contrast", "label": "SHOT 01 // 痛点对撞 · 离线聊天框 vs 24h 双机数字员工", "transitionSec": 0.32},
        {"id": "s2_proof", "t": s2_t, "scene": "shot2_live_wakeup", "label": "SHOT 02 // 真机实录 · 手机发指令穿透唤醒家里电脑", "transitionSec": 0.35},
        {"id": "s3_cost", "t": s3_t, "scene": "shot3_cost_balance", "label": "SHOT 03 // 算力账本 · 拆开大脑与肌肉立省 90%", "transitionSec": 0.32},
        {"id": "s4_arch", "t": s4_t, "scene": "shot4_topology_flow", "label": "SHOT 04 // 三步架构 · 云机调度 × Tailscale 专线 × 本地 3060", "transitionSec": 0.38},
        {"id": "s5_showcase", "t": s5_t, "scene": "shot5_triple_showcase", "label": "SHOT 05 // 实战战绩 · 自动巡逻 + 本地满血配音 + 视频自举渲染", "transitionSec": 0.35},
        {"id": "s6_cta", "t": s6_t, "scene": "shot6_summary_cta", "label": "SHOT 06 // 架构图谱 · 避坑清单与同款环境交流", "transitionSec": 0.35},
    ]

    t_c2 = find_t("电脑一锁屏就断联", 4.2)
    t_c4 = find_t("远程调显卡", 14.0)
    t_c8 = find_t("零公网端口暴露", 38.0)
    t_c10 = find_t("甚至你现在看到的这条视频", 54.0)

    beats = [
        {"t": 0.0, "strength": 1.0, "kind": "downbeat"},
        {"t": round(t_c2, 3), "strength": 0.8, "kind": "accent"},
        {"t": s2_t, "strength": 1.0, "kind": "downbeat"},
        {"t": round(t_c4, 3), "strength": 0.85, "kind": "accent"},
        {"t": s3_t, "strength": 1.0, "kind": "downbeat"},
        {"t": s4_t, "strength": 1.0, "kind": "downbeat"},
        {"t": round(t_c8, 3), "strength": 0.9, "kind": "accent"},
        {"t": s5_t, "strength": 1.0, "kind": "downbeat"},
        {"t": round(t_c10, 3), "strength": 0.95, "kind": "accent"},
        {"t": s6_t, "strength": 1.0, "kind": "downbeat"},
    ]

    sfx_events = [
        {"kind": "ui_pop", "t": 0.08, "gain_db": -10.5, "freq": 720.0},
        {"kind": "ui_click", "t": round(t_c2, 3), "gain_db": -12.0},
        {"kind": "ui_pop", "t": s2_t, "gain_db": -9.5, "freq": 780.0},
        {"kind": "chime", "t": round(t_c4, 3), "gain_db": -11.5, "freq": 1046.5},
        {"kind": "ui_pop", "t": s3_t, "gain_db": -9.5, "freq": 820.0},
        {"kind": "ui_pop", "t": s4_t, "gain_db": -9.5, "freq": 880.0},
        {"kind": "ui_click", "t": round(t_c8, 3), "gain_db": -12.0},
        {"kind": "ui_pop", "t": s5_t, "gain_db": -9.5, "freq": 920.0},
        {"kind": "chime", "t": round(t_c10, 3), "gain_db": -10.0, "freq": 1174.66},
        {"kind": "chime", "t": s6_t, "gain_db": -10.5, "freq": 1318.5},
    ]

    bgm_wav = os.path.join(proj, "audio", "bgm_013.wav")
    synth_apple_tech_bgm(bgm_wav, dur_total, bpm=104.0)

    os.makedirs(os.path.join(proj, "public"), exist_ok=True)
    mix_audio = os.path.join(proj, "audio", "mix_013.wav")
    pub_audio = os.path.join(proj, "public", "mix_013.wav")

    audio_cfg = {
        "bgm_style": "apple_tech",
        "bpm": 104.0,
        "bgm_gain_db": -19.5,
        "duck_depth": 0.72,
        "sfx_paradigm": "ui_pop",
    }

    BPA.synthesize_mix(
        voice_out,
        dur_total,
        segments,
        beats,
        mix_audio,
        seed=13,
        audio_cfg=audio_cfg,
        sfx_events=sfx_events,
        bgm_wav=bgm_wav,
    )
    subprocess.run(["cp", "-f", mix_audio, pub_audio], check=True)

    timeline = {
        "id": "013-dual-machine-agent",
        "title": "手机发句话，云机 24h 唤醒家里电脑干活",
        "stageMode": "light_bento",
        "subtitleMode": "capsule_pill",
        "fps": 30,
        "width": 1920,
        "height": 1080,
        "durationSec": dur_total,
        "audioFile": "mix_013.wav",
        "hasAudio": True,
        "segments": segments,
        "beats": beats,
        "cues": cues,
    }
    with open(os.path.join(proj, "src", "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print(f"Built 013 master audio & locked timeline ({dur_total}s), segments:")
    for s in segments:
        print(f"  {s['id']}: t={s['t']}s")


if __name__ == "__main__":
    main()
