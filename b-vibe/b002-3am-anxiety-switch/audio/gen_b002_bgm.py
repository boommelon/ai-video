import os, sys, time
sys.path.insert(0, r"E:\tools\music\ACE-Step-1.5")
os.chdir(r"E:\tools\music\ACE-Step-1.5")
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music

out = r"E:\tools\music\out_b002"
os.makedirs(out, exist_ok=True)
dit = AceStepHandler()
msg, ok = dit.initialize_service(
    project_root=os.getcwd(), config_path="acestep-v15-turbo",
    device="auto", offload_to_cpu=True, offload_dit_to_cpu=True
)
if not ok:
    print("INIT FAILED:", msg, flush=True)
    sys.exit(1)
llm = LLMHandler()

# Two distinct playful 128 BPM electronic tracks for 3AM pop-vector comedy
tracks = [
    (
        "b002_bouncy_v1",
        "playful bouncy quirky 128 bpm electro-pop and chiptune synth funk, punchy tight kick and crisp snare, rubbery funky synth bass, mischievous marimba and plucky bell melody, energetic cartoon groove, clean modern studio master, instrumental",
        42,
    ),
    (
        "b002_bouncy_v2",
        "upbeat cheeky 128 bpm future bass and indie electronic groove, snappy percussion, bouncy pizzicato synth plucks, comedic playful build-up with warm cozy Rhodes electric piano chords, crisp high-energy studio master, instrumental",
        108,
    ),
]

for name, cap, sd in tracks:
    t0 = time.time()
    p = GenerationParams(
        task_type="text2music", thinking=False, caption=cap, lyrics="[Instrumental]",
        instrumental=True, vocal_language="unknown", bpm=128, keyscale="F major",
        timesignature="4/4", duration=25.0, inference_steps=8, guidance_scale=1.5, seed=sd
    )
    r = generate_music(
        dit, llm, params=p,
        config=GenerationConfig(batch_size=1, audio_format="flac"),
        save_dir=out
    )
    if r.success:
        dst = os.path.join(out, f"{name}.flac")
        if os.path.exists(dst):
            os.remove(dst)
        os.replace(r.audios[0]["path"], dst)
        print(f"OK {dst} in {time.time()-t0:.1f}s", flush=True)
    else:
        print(f"FAIL {name}: {r.error}", flush=True)
