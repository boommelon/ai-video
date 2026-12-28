"""Speech job isolation and validation. No model or network access on import."""
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
from uuid import uuid4
import wave

import narrative_templates as NT

MODEL = "pretrained_models/Fun-CosyVoice3-0.5B"
COSY = r"E:\tools\tts\CosyVoice"
PYTHON = COSY + r"\.venv\Scripts\python.exe"


def valid_id(cid):
    return (isinstance(cid, str) and re.fullmatch(r"[\w-][\w. -]*", cid)
            and cid[-1] not in ". "
            and not re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]", cid.split(".")[0].upper()))


def validate_chunks(chunks):
    seen = set()
    for chunk in chunks:
        cid = chunk.get("id") if isinstance(chunk, dict) else None
        if not valid_id(cid) or cid.casefold() in seen:
            raise ValueError(f"Invalid or duplicate speech id: {cid!r}")
        seen.add(cid.casefold())
        if not isinstance(chunk.get("text"), str) or not chunk["text"].strip():
            raise ValueError(f"Empty speech text: {cid}")


def utterance(cfg, chunk):
    instruction, speed, _ = NT.resolve_chunk_prosody(cfg, chunk)
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError("Expected positive finite speech speed")
    return dict(text=chunk["text"], instruct=instruction, speed=speed)


@contextmanager
def project_lock(folder):
    """Serialize TTS writers. The OS releases the advisory lock on process exit."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Speech batch already active or directory cannot be locked") from exc
        yield


def pcm_info(path):
    """Read actual PCM, including the tail. A valid header can outlive a broken transfer."""
    try:
        with wave.open(str(path), "rb") as wav:
            frames, rate = wav.getnframes(), wav.getframerate()
            if (wav.getnchannels() != 1 or wav.getsampwidth() != 2 or
                    wav.getcomptype() != "NONE" or not frames or rate <= 0):
                raise ValueError(f"Expected nonempty mono PCM16: {path}")
            remaining, audible = frames, False
            while remaining:
                n = min(remaining, 65536)
                data = wav.readframes(n)
                if len(data) != n * 2:
                    raise ValueError(f"Truncated speech data: {path}")
                audible = audible or any(data)
                remaining -= n
            if not audible:
                raise ValueError(f"Silent speech data: {path}")
        return {"frames": frames, "rate": rate}
    except (EOFError, wave.Error) as exc:
        raise ValueError(f"Invalid speech WAV: {path}") from exc


# This runs inside the configured Windows environment. Slot numbers are local
# to one invocation. Project names and chunk ids never become remote paths.
RUNNER = """import hashlib, json, sys, wave
from pathlib import Path
sys.path.append('third_party/Matcha-TTS')
import torch
from cosyvoice.cli.cosyvoice import AutoModel

raw = Path(sys.argv[1]).read_bytes()
spec = json.loads(raw)
folder = Path(spec['batch'])
folder.mkdir()
model = AutoModel(model_dir=spec['model'], fp16=True)
receipt = dict(job_sha=hashlib.sha256(raw).hexdigest(), files=[])
for slot, ch in enumerate(spec['chunks']):
    torch.cuda.empty_cache()
    parts = [o['tts_speech'] for o in model.inference_instruct2(
        ch['text'], ch['instruct'], spec['prompt_wav'], stream=False,
        speed=ch['speed'], text_frontend=False)]
    wav = torch.cat(parts, dim=1).detach().cpu().float()
    if wav.ndim != 2 or wav.shape[0] != 1 or not torch.isfinite(wav).all():
        raise ValueError("Expected finite mono speech")
    path = folder / f'{slot}.wav'
    pcm = (wav.clamp(-1, 1) * 32767).round().numpy().astype('<i2')
    with wave.open(str(path), 'wb') as output:
        output.setparams((1, 2, model.sample_rate, 0, 'NONE', ''))
        output.writeframes(pcm.tobytes())
    receipt['files'].append(dict(slot=slot, frames=wav.shape[1], rate=model.sample_rate,
                                 sha=hashlib.sha256(path.read_bytes()).hexdigest()))
(folder / 'receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
"""


def synthesize(cfg, jobs, sftp):
    host = cfg.get("remote_host", "render-host")
    root = cfg.get("remote_cosy_dir", COSY)
    python = cfg.get("remote_python", PYTHON)
    if (not host or host.startswith("-") or any(c.isspace() for c in host)
            or any(not value or any(c in value for c in '\r\n"%!') for value in (root, python))):
        raise ValueError("Invalid speech host or Windows path")
    base = "/" + root.replace("\\", "/").strip("/")
    batch = "_studio_" + uuid4().hex
    spec = dict(batch=batch, model=MODEL, prompt_wav=cfg.get("prompt_wav", "ref_yunxi.wav"),
                chunks=[utterance(cfg, ch) for ch, _ in jobs])
    raw = json.dumps(spec, ensure_ascii=False).encode("utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        script, job = folder / (batch + ".py"), folder / (batch + ".json")
        receipt = folder / "receipt.json"
        script.write_text(RUNNER, encoding="utf-8")
        job.write_bytes(raw)
        sftp(host, "put", [(p.as_posix(), f"{base}/{p.name}") for p in (script, job)])
        command = f'cd /d "{root}" && "{python}" -X utf8 {script.name} {job.name}'
        subprocess.run(["ssh", host, command], check=True)
        sftp(host, "get", [(f"{base}/{batch}/receipt.json", receipt.as_posix())] + [
            (f"{base}/{batch}/{i}.wav", path.as_posix()) for i, (_, path) in enumerate(jobs)])
        expected = {"job_sha": hashlib.sha256(raw).hexdigest(), "files": []}
        for slot, (_, path) in enumerate(jobs):
            expected["files"].append(dict(slot=slot, **pcm_info(path),
                                          sha=hashlib.sha256(path.read_bytes()).hexdigest()))
        if json.loads(receipt.read_bytes()) != expected:
            raise ValueError("Speech receipt does not match batch, files or sample counts")
    return batch
