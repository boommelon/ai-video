"""Regression coverage for the source -> speech -> audio -> render cache chain."""
from pathlib import Path
import random
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import studio


class SourceChanges(unittest.TestCase):
    def setUp(self):
        self.proj = Path(self.enterContext(TemporaryDirectory())) / "验收 子目录"
        studio.cmd_init(self.proj, "A", "test", "验收")
        self.ep = studio.load_episode(self.proj)

    def save(self):
        studio.write_json(self.proj / "episode.json", self.ep)

    def next(self):
        return studio.cmd_status(self.proj)["next"]["stage"]

    def test_changed_speech_precedes_render(self):
        cfg = self.ep["tts"]
        cfg.update(enabled=True, chunks=[dict(id="a", text="第一句")])
        self.save()
        path = self.proj / "audio/chunks/a.wav"
        path.write_bytes(b"voice")
        record = dict(sig=studio._chunk_sig(cfg, cfg["chunks"][0]), wav_sha=studio.sha256_file(path))
        studio.save_stage(self.proj, "tts", dict(status="done", chunks={"a": record}))
        self.assertEqual(self.next(), "audio")
        cfg["chunks"][0]["text"] = "改了台词"
        self.save()
        self.assertEqual(self.next(), "tts")
        with self.assertRaisesRegex(ValueError, "stale speech"):
            studio.cmd_audio(self.proj)
        cfg["chunks"][0]["text"] = "第一句"
        self.save()
        path.write_bytes(b"changed")
        self.assertEqual(self.next(), "tts")

    def test_tts_receipt_cannot_fall_back_to_manual_inputs(self):
        self.ep["tts"].update(enabled=True, chunks=[dict(id="line", text="voice")])
        self.save()
        (self.proj/"audio/chunks/line.wav").write_bytes(b"manual")
        self.assertEqual(self.next(), "audio")
        for receipt in (dict(status="done",chunks={}), dict(status="failed")):
            studio.save_stage(self.proj, "tts", receipt)
            self.assertEqual(self.next(), "tts")
            with self.assertRaisesRegex(ValueError, "stale speech"):
                studio.cmd_audio(self.proj)

    def test_camera_asset_cache_and_unrelated_output(self):
        self.ep.update(camera=True, camera_sheet="shots.json")
        self.save()
        studio.write_json(self.proj / "src/timeline.json", {"durationSec": 2})
        studio.write_json(self.proj / "shots.json", {"edits": [{"left_clip": "a.mp4", "right_clip": "b.mp4"}]})
        def digest():
            return studio._src_tree_sha(self.proj)
        base = digest()
        (self.proj / "out/unused.mp4").write_bytes(b"not part of this edit")
        self.assertEqual(digest(), base)
        for name in ("a", "b"):
            f = self.proj / f"out/{name}.mp4"
            f.write_bytes(b"one")
            self.assertNotEqual(base, digest())
            base = digest()
            f.write_bytes(b"two")
            self.assertNotEqual(base, digest())
            base = digest()

    def test_mix_cache_and_rollback(self):
        # A local noise bed (no music, voices, remote tools or alignment models).
        path = self.proj / "audio/room.wav"
        rng = random.Random(17)
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, 48000, 0, "NONE", ""))
            out.writeframes(struct.pack("<96000h", *(rng.randint(-1500, 1500) for _ in range(96000))))
        self.ep["audio"].update(target_dur_s=2, external_bgm_wav="audio/room.wav")
        self.save()
        self.assertEqual(self.next(), "audio")
        first = studio.cmd_audio(self.proj)
        self.assertEqual(first["status"], "done")
        self.assertEqual(self.next(), "render")
        self.assertEqual(studio.cmd_audio(self.proj)["status"], "cached")
        files = list(studio._audio_files(self.proj, self.ep).values())+[self.proj/"state.json"]
        old = {p: p.read_bytes() for p in files}
        self.ep["audio"]["ducking"] = {"attack_ms": 150}
        self.save()
        self.assertEqual(self.next(), "audio")
        with patch.object(studio, "save_stage", side_effect=OSError("receipt failed")):
            with self.assertRaisesRegex(OSError, "receipt failed"):
                studio.cmd_audio(self.proj)
        self.assertTrue(all(p.read_bytes() == data for p, data in old.items()))
        self.ep["audio"].pop("ducking")
        self.save()
        (self.proj/"audio/stems/music.wav").write_bytes(b"bad")
        self.assertEqual(self.next(), "audio")
        self.assertEqual(studio.cmd_audio(self.proj)["status"], "done")
        self.ep["audio"].pop("external_bgm_wav")
        self.save()
        self.assertEqual(self.next(), "audio")
        with self.assertRaisesRegex(ValueError, "mix is stale"):
            studio.cmd_render(self.proj)
        self.assertEqual(studio.cmd_audio(self.proj)["status"], "detached")
        self.assertFalse(studio.read_json(self.proj/"src/timeline.json")["hasAudio"])
        self.assertTrue((self.proj/"public/mix_test.wav").is_file())
        self.assertEqual(self.next(), "render")
        self.ep["audio"]["external_bgm_wav"] = "audio/room.wav"
        self.ep["audio"]["master_wav"] = "audio/room.wav"
        self.save()
        with self.assertRaisesRegex(ValueError, "overlap"):
            studio.cmd_audio(self.proj)


if __name__ == "__main__":
    unittest.main()
