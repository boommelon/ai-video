import os, sys, time
sys.path.insert(0, r"E:\tools\music\ACE-Step-1.5")
os.chdir(r"E:\tools\music\ACE-Step-1.5")
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music

out = r"E:\tools\music\out_b003"
os.makedirs(out, exist_ok=True)

dit = AceStepHandler()
msg, ok = dit.initialize_service(
    project_root=os.getcwd(), config_path="acestep-v15-turbo",
    device="auto", offload_to_cpu=True, offload_dit_to_cpu=True
)
print("INIT:", ok, flush=True)
if not ok:
    sys.exit(1)
llm = LLMHandler()

jobs = [
    (
        "cymatics_v1_zimmer.flac", 42,
        "breathtaking Hans Zimmer and Max Richter style neo-classical cinematic electronic score, 120 bpm, D minor, starts with mysterious deep sub bass pulse and delicate felt piano arpeggios, builds tension with soaring solo cello and crystalline harmonic bells, explodes into majestic euphoric orchestral string swell and massive cinematic percussion climax, ultra clean museum audiophile studio master",
    ),
    (
        "cymatics_v2_epic_arp.flac", 108,
        "awe-inspiring Interstellar and Olafur Arnalds style cinematic ambient electronic instrumental, 120 bpm, D minor, hypnotic shimmering glass harp and analog synth arpeggio over deep warm sub bass, emotional sweeping violin strings building to a goosebump-inducing grand resonant drop with crisp sub-kick and ethereal golden choir pad, pristine hi-fi master",
    ),
    (
        "cymatics_v3_luxury_pulse.flac", 777,
        "high-fashion luxury Apple keynote cinematic electronic orchestral instrumental, 120 bpm, D minor, razor sharp minimal pulsing sub bass and resonant crystal marimba harmonics, rising tension with taut staccato strings, dramatic pause then monumental wide orchestral brass and lush warm synth wave climax, immaculate dynamic range, audiophile mix",
    ),
    (
        "cymatics_v4_celestial.flac", 2026,
        "hypnotic sacred geometry dark luxury cinematic score, 120 bpm, D minor, haunting solo cello and crystalline piano harmonics in vast cathedral reverb, evolving rhythmic pulse with sparkling bell overtones, dramatic emotional crescendo into radiant majestic strings and deep resonant sub bass, cinema IMAX master",
    ),
]

for fname, sd, cap in jobs:
    t0 = time.time()
    p = GenerationParams(
        task_type="text2music", thinking=False, caption=cap, lyrics="[Instrumental]",
        instrumental=True, bpm=120, keyscale="D minor", timesignature="4/4",
        duration=28.0, inference_steps=8, guidance_scale=1.5, seed=sd
    )
    r = generate_music(dit, llm, params=p, config=GenerationConfig(batch_size=1, audio_format="flac"), save_dir=out)
    if r.success:
        dst = os.path.join(out, fname)
        if os.path.exists(dst):
            os.remove(dst)
        os.replace(r.audios[0]["path"], dst)
        print(f"OK {fname} in {time.time()-t0:.1f}s", flush=True)
    else:
        print("FAIL", fname, r.status_message, flush=True)
