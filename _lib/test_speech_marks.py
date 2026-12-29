"""Local Studio -> WAV -> recut PCM. Only seeded calibration noise and clicks."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import numpy as np
from scipy.signal import correlate

import build_proto_audio as audio
from edit_map import compile_edit
import recut
import recut_media
import studio


class SpeechMix(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(dir=Path.cwd()))) / "校准 双段"
        (self.root / "audio/chunks").mkdir(parents=True)
        self.timeline = self.root / "src/timeline.json"
        self.master = self.root / "public/mix_demo.wav"
        self.source = self.root / "audio/takes.json"
        self.marks = {}
        self.chunks = [dict(id="first", text="开", gap_after=.2), dict(id="reply", text="开", gap_after=0)]
        self.cfg = dict(bgm_style="none", lead_in_sec=0, speech_marks="audio/takes.json",
                        segments=[dict(id="dark", t=0), dict(id="light", anchor=dict(chunk="reply"))],
                        beats=[dict(anchor=dict(chunk="first")), dict(anchor=dict(match="开", occurrence=2))],
                        sfx=[dict(segment="light", kind="ui_click", pan=1)],
                        cues=[dict(match=dict(chunk=c["id"]), display=c["text"]) for c in self.chunks])
        self.ep = dict(id="demo", title="校准", line="A", design_mode="blank", fps=30,
                       tts=dict(enabled=False, chunks=self.chunks), audio=self.cfg)
        for cid in ("first", "reply"):
            self.take(cid, [(2400, 12000)])
        self.save()

    def take(self, cid, spans, size=12000):
        noise = np.zeros(size, dtype="<i2")
        stamps = []
        for a, b in spans:
            noise[a:b] = np.random.default_rng(a).integers(-2800, 2800, b-a)
            noise[b-480] = 9500
            stamps.append(dict(c="开", t0=a/24000, t1=b/24000))
        if size > spans[-1][1] + 25:
            noise[size-25] = 9000  # Tail transient beyond the last complete centisecond.
        path = self.root / f"audio/chunks/{cid}.wav"
        with wave.open(str(path), "wb") as wav:
            wav.setparams((1, 2, 24000, 0, "NONE", ""))
            wav.writeframes(noise.tobytes())
        self.marks[cid] = dict(wav_sha256=studio.sha256_file(path), stamps=stamps)

    def save(self):
        studio.write_json(self.source, self.marks)
        studio.write_json(self.root / "episode.json", self.ep)

    def cli(self, *args):
        result = subprocess.run([sys.executable, "-X", "utf8", studio.__file__, self.root, *args],
                                capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def check_click(self, expected, length):
        # Hard-right click, identical calibration pulses on both sides.
        sfx = audio.load_48k_stereo(self.root / "audio/stems/sfx.wav")
        pcm = audio.load_48k_stereo(self.master)
        self.assertEqual(len(pcm), length)
        self.assertEqual(len(sfx), length)
        click = sfx[:, 1] - sfx[:, 0]
        self.assertEqual(np.flatnonzero(click)[0], expected)
        # Mastering can pre-ring. Locate the complete transient, including its polarity.
        self.assertEqual(np.argmax(correlate(pcm[:, 1] - pcm[:, 0], click)), length - 1)
        return pcm

    def test_pause_moves_picture_caption_and_audio_without_losing_tail(self):
        for gap, frame in ((.2, 24), (.5, 33)):
            self.chunks[0]["gap_after"] = gap
            self.save()
            self.assertEqual(self.cli("audio")["status"], "done")
            self.assertEqual(studio.cmd_audio(self.root)["status"], "cached")
            doc = studio.read_json(self.timeline)
            self.assertEqual([b["t"] for b in doc["beats"]], [.1, frame/30])
            self.assertEqual(doc["segments"][1]["t"], frame/30)
            self.assertEqual(compile_edit(doc)["shots"][1]["start"], frame)
            end = (frame + 12) * 1600
            pcm = self.check_click(frame * 1600, end)
            self.assertEqual(round(doc["cues"][1]["speechT0"] * 48000), frame * 1600)
            self.assertEqual(round(doc["cues"][1]["t1"] * 48000), end)
            self.cli("captions", "--layout", "landscape", "--stamps", "audio/char_stamps.json", "--replace")
            vtt = (self.root / "out/captions.vtt").read_text(encoding="utf-8")
            self.assertIn(f"{(frame-1)/30:06.3f} --> 00:00:{end/48000:06.3f}", vtt)
            single = recut.plan(doc, cues=["c2"])
            self.assertEqual(single["spans"][0]["audio_out"], end / 48000)
            plan = self.cli("recut", "--cues", "c2", "c1")
            folder = self.root / str(frame)
            folder.mkdir()
            cut = np.fromfile(recut_media._audio(self.master, folder, plan, 30), "<f4").reshape(-1, 2)
            self.assertEqual(np.argmax(abs(pcm[-3000:, 0])), 3000-960)
            boundary = (frame-1) * 1600
            np.testing.assert_array_equal(cut, np.concatenate([pcm[boundary:], pcm[:boundary]]))

    def test_unrepresentable_last_scene_and_duplicate_ids_leave_previous_mix(self):
        self.take("reply", [(2400,11760)])
        self.save()
        studio.cmd_audio(self.root)
        before = self.master.read_bytes(), self.timeline.read_bytes()
        for seg in [dict(id="light",anchor=dict(chunk="reply",edge="end")),
                    dict(id="dark",anchor=dict(chunk="reply"))]:
            self.cfg["segments"][1] = seg
            self.save()
            with self.assertRaisesRegex(ValueError, "empty or reversed shot|duplicate shot id"):
                studio.cmd_audio(self.root)
            self.assertEqual(before,(self.master.read_bytes(), self.timeline.read_bytes()))

    def test_first_scene_and_last_beat_require_visible_time(self):
        self.take("reply", [(2400,11760)])
        self.cfg["beats"] = [dict(anchor=dict(chunk="reply",edge="end"))]
        self.save()
        with self.assertRaisesRegex(ValueError, "after last visible"):
            studio.cmd_audio(self.root)
        self.cfg["beats"] = []
        self.cfg["segments"] = self.cfg["segments"][1:]
        self.save()
        with self.assertRaisesRegex(ValueError,"F0"):
            studio.cmd_audio(self.root)
        self.assertFalse(self.timeline.exists())
        self.assertFalse(self.master.exists())

    def test_new_take_moves_second_release_at_submillisecond_precision(self):
        self.ep.update(line="B", fps=24, width=1080, height=1920)
        self.chunks[1]["text"] = "开，开！"
        second = dict(chunk="reply", match="开", occurrence=2)
        release = dict(cue="answer", edge="end")
        self.cfg.update(lead_in_sec=.05, beats=[dict(anchor=release, offset=.01)],
                        sfx=[dict(anchor=release, offset=.01, kind="ui_click", pan=1)],
                        cues=[dict(id="answer", match=second, display="开")])
        self.cfg["segments"][1].update(anchor=release, offset=.01)
        for b in (9001, 10237):
            self.take("reply", [(300, 6000), (6100, b)], size=12053)
            self.save()
            self.assertEqual(studio.cmd_audio(self.root)["status"], "done")
            doc = studio.read_json(self.timeline)
            target = 36000 + b*2 + 480
            self.assertEqual(doc["beats"][0]["t"], target / 48000)
            self.assertEqual(doc["segments"][1]["t"], target / 48000)
            pcm = self.check_click(target, 62000)
            self.assertEqual(np.argmax(abs(pcm[60000:, 0])), 56)
            cue = doc["cues"][0]
            self.assertEqual(cue["t0"], 1.)
            self.assertEqual(round(cue["speechT1"]*48000), target - 480)
            self.assertEqual(round(cue["t1"]*48000), 60106)
            plan = recut.plan(doc, cues=["answer"])
            self.assertEqual(plan["spans"][0]["end"], 31)
            folder = self.root / str(b)
            folder.mkdir()
            cut = np.fromfile(recut_media._audio(self.master, folder, plan, 24), "<f4").reshape(-1, 2)
            np.testing.assert_array_equal(cut[:12106], pcm[48000:60106])
            self.assertFalse(cut[12106:].any())

    def test_cleaned_legacy_alignment_and_short_breath(self):
        # Stub only the optional analysis tools. All source and output samples are local.
        stamps = [("开", .1, .39), ("开", .4, .8)]
        tools = {
            "align_zh": SimpleNamespace(keep=str.isalnum, align=lambda *a, **kw: (stamps, 1)),
            "voice_metrics": SimpleNamespace(metrics=lambda *a, **kw: {}),
            "soundfile": SimpleNamespace(
                read=lambda path, **kw: (audio._decode(path, 24000, 1), 24000),
                write=audio._float_wav),
        }
        with patch.dict(sys.modules, tools), patch.object(audio, "clean_chunk", lambda y, **kw: y[:9600]):
            _, duration, cues, seek = audio.build_voice_and_align(
                self.root, [("first", "开", 0), ("reply", "开", 0)], [("开", "开", [])]*2, lead_in_sec=0)
            self.assertEqual(seek.spans["reply"], (9600, 19200))
            self.assertEqual(seek("开", 0), .1)
            self.assertEqual(seek(dict(chunk="reply"), 0), .4)
            self.assertEqual(seek(dict(cue="c1", edge="end"), 0), .39)
            self.assertEqual(cues[0]["t1"], .39)
            self.assertEqual(cues[1]["t0"], .39)
            self.assertEqual(cues[1]["t1"], duration)
            stamps[1] = ("开", .395, .8)
            with self.assertRaisesRegex(ValueError, "misplaced"):
                audio.build_voice_and_align(self.root, [("first", "开", 0), ("reply", "开", 0)],
                                            [(dict(chunk="reply"), "开", [])], lead_in_sec=0)

    def test_ambiguous_and_invalid_marks_leave_last_mix_intact(self):
        studio.cmd_audio(self.root)
        before = self.master.read_bytes(), self.timeline.read_bytes()
        for bad in (dict(match="开"), dict(match="开开"), dict(chunk="wrong"), dict(cue="unknown"), {},
                    dict(chunk="first", occurrence=1), dict(match="开", occurrence=True),
                    dict(match="开", occurrence=3), dict(chunk="reply", edge="last")):
            self.cfg["beats"][1]["anchor"] = bad
            self.save()
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                studio.cmd_audio(self.root)
        self.assertEqual(before, (self.master.read_bytes(), self.timeline.read_bytes()))

    def test_stale_annotations_and_concurrent_edits(self):
        studio.cmd_audio(self.root)
        state = (self.root / "state.json").read_bytes()
        self.marks["reply"]["stamps"][0]["t0"] = .09
        self.save()
        self.assertEqual(studio.cmd_status(self.root)["next"]["stage"], "audio")
        original = studio._mix_episode

        def edit_during_mix(*args):
            doc = original(*args)
            self.source.write_bytes(self.source.read_bytes() + b" ")
            return doc

        with patch.object(studio, "_mix_episode", edit_during_mix), self.assertRaisesRegex(RuntimeError, "inputs"):
            studio.cmd_audio(self.root)
        self.take("reply", [(2600, 12000)])
        with self.assertRaisesRegex(ValueError, "current WAV"):
            studio.cmd_audio(self.root)
        self.assertEqual(state, (self.root / "state.json").read_bytes())

    def test_paths_and_external_edit(self):
        studio.cmd_audio(self.root)
        doc = studio.read_json(self.timeline)
        doc["beats"][1]["t"] = .96
        studio.write_json(self.timeline, doc)
        with self.assertRaisesRegex(ValueError, "edited beats"):
            studio.cmd_audio(self.root)
        self.assertEqual(doc, studio.read_json(self.timeline))
        link = self.root / "alias"
        link.symlink_to(self.root.parent, target_is_directory=True)
        for path in ("../file", str(self.source), "alias/file", "audio/char_stamps.json"):
            self.cfg["speech_marks"] = path
            self.save()
            with self.subTest(path=path), self.assertRaises(ValueError):
                studio.cmd_audio(self.root)


if __name__ == "__main__":
    unittest.main()
