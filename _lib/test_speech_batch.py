"""Speech handoff with a local transport stub. No accounts, network or model."""
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import speech_batch
import studio


class SpeechBatch(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "中文 项目"
        self.root.mkdir()
        self.dest = self.root / "audio/chunks"
        self.ep = dict(id="shared", tts=dict(enabled=True, chunks=[
            dict(id="a", text="出发"), dict(id="b", text="到达")]))
        self.save()
        self.jobs = []
        self.fault = ""
        self.enterContext(patch.object(studio, "_sftp_batch", self.transport))
        self.ssh = self.enterContext(patch.object(subprocess, "run"))

    def save(self):
        studio.write_json(self.root / "episode.json", self.ep)

    def transport(self, host, operation, files):
        if operation == "put":
            script, spec = files
            self.raw = Path(spec[0]).read_bytes()
            self.jobs.append(json.loads(self.raw))
            batch = self.jobs[-1]["batch"]
            self.assertTrue(script[1].endswith(f"/{batch}.py"))
            self.assertTrue(spec[1].endswith(f"/{batch}.json"))
            compile(Path(script[0]).read_text(encoding="utf-8"), script[1], "exec")
            return
        job = self.jobs[-1]
        self.assertIn(job["batch"], self.ssh.call_args.args[0][-1])
        self.assertEqual(len(files), len(job["chunks"]) + 1)
        receipt = dict(job_sha=hashlib.sha256(self.raw).hexdigest(), files=[])
        for i, (src, dst) in enumerate(files[1:]):
            self.assertTrue(src.endswith(f"/{job['batch']}/{i}.wav"))
            path = Path(dst)
            self.assertNotEqual(path.parent, self.dest)
            with wave.open(dst, "wb") as handle:
                handle.setparams((1, 2, 24000, 0, "NONE", ""))
                handle.writeframes(bytes([0 if self.fault == "silent" else i + len(self.jobs), 0]) * 8)
            if self.fault == "partial":
                raise OSError("transfer stopped")
            if self.fault == "short":
                path.write_bytes(path.read_bytes()[:-2])
            receipt["files"].append(dict(slot=i, frames=8, rate=24000, sha=studio.sha256_file(path)))
            if self.fault == "corrupt":
                path.write_bytes(path.read_bytes()[:-2] + b"xx")
        if self.fault == "old":
            receipt["job_sha"] = "stale"
        if self.fault == "missing":
            receipt["files"].pop()
        if self.fault == "reordered":
            receipt["files"].reverse()
        if self.fault == "rate":
            receipt["files"][0]["rate"] = 16000
        if self.fault == "edit":
            self.ep["tts"]["chunks"][0]["text"] = "改稿"
            self.save()
        if self.fault == "other":
            studio.save_stage(self.root, "cover", dict(status="new"))
        studio.write_json(Path(files[0][1]), receipt)

    def snapshot(self):
        return {p: p.read_bytes() for p in [self.root / "state.json", *self.dest.glob("*.wav")]}

    def test_same_text_different_takes_and_local_reuse(self):
        chunks = self.ep["tts"]["chunks"]
        chunks.extend([dict(id="重复", text="出发", gap_after=.7), dict(id="d", text="出发", take=2)])
        self.save()
        first = studio.cmd_tts(self.root)
        self.assertEqual(first["synthesized"], ["a", "b", "d"])
        self.assertEqual(first["reused"], ["重复"])
        self.assertEqual(studio.cmd_tts(self.root)["cached"], ["a", "b", "重复", "d"])
        chunks[1].update(id="改名", gap_after=.5)
        self.save()
        self.assertEqual(studio.cmd_tts(self.root)["reused"], ["改名"])
        self.assertEqual(len(self.jobs), 1)
        chunks[1].update(speed=1.2)
        self.save()
        self.assertEqual(studio.cmd_tts(self.root)["synthesized"], ["改名"])
        self.assertNotEqual(self.jobs[0]["batch"], self.jobs[1]["batch"])
        self.ep["tts"]["voice_revision"] = "v2"
        self.save()
        self.assertEqual(studio.cmd_tts(self.root)["synthesized"], ["a", "改名", "d"])

    def test_bad_transfers_do_not_publish(self):
        studio.cmd_tts(self.root)
        original = self.snapshot()
        for fault in ("partial", "old", "silent", "short", "corrupt", "missing", "rate", "reordered", "edit"):
            self.fault = fault
            with self.subTest(fault=fault):
                with self.assertRaises((ValueError, OSError, RuntimeError)):
                    studio.cmd_tts(self.root, force=True)
                self.assertEqual(self.snapshot(), original)

    def test_state_change_and_last_publish_failure(self):
        studio.cmd_tts(self.root)
        original = self.snapshot()
        replace = Path.replace

        def fail_state(src, dest):
            if dest == self.root / "state.json":
                raise OSError("cannot commit")
            return replace(src, dest)

        with patch.object(Path, "replace", fail_state), self.assertRaises(OSError):
            studio.cmd_tts(self.root, force=True)
        self.assertEqual(self.snapshot(), original)
        self.fault = "other"
        with self.assertRaises(RuntimeError):
            studio.cmd_tts(self.root, force=True)
        self.assertEqual(studio.load_state(self.root)["stages"]["cover"]["status"], "new")
        self.assertEqual((self.dest / "a.wav").read_bytes(), original[self.dest / "a.wav"])

    def test_lock_and_invalid_ids_fail_before_transport(self):
        with speech_batch.project_lock(self.dest), self.assertRaises(RuntimeError):
            studio.cmd_tts(self.root)
        for name in ("a", "A", "../other", "z/1", "CON", "", "b.", "a\n"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.ep["tts"]["chunks"][1]["id"] = name
                self.save()
                studio.cmd_tts(self.root)
        self.ssh.assert_not_called()
        self.assertFalse(self.jobs)

    def test_preserve_provenance_and_rebuild_only_corruption(self):
        studio.cmd_tts(self.root)
        previous = self.snapshot()
        self.ep["tts"]["enabled"] = False
        self.save()
        self.assertEqual(studio.cmd_tts(self.root)["status"], "skipped")
        self.assertEqual(previous, self.snapshot())
        self.ep["tts"]["enabled"] = True
        self.save()
        (self.dest / "a.wav").write_bytes(b"bad")
        self.assertEqual(studio.cmd_tts(self.root)["synthesized"], ["a"])
        self.assertEqual((self.dest / "b.wav").read_bytes(), previous[self.dest / "b.wav"])


if __name__ == "__main__":
    unittest.main()
