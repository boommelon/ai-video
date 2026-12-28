"""Isolated noise pulses, silence and locally generated Foley. No music or TTS."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile
from scipy.signal import correlate

import build_proto_audio as audio
from dialogue_duck import background_gain


class Envelope(unittest.TestCase):
    def test_hold_release_and_overlapping_lines(self):
        lines = [(.3, .5), (.6, .7), (.65, .8)]
        gain = background_gain(1500, 1000, lines=lines, depth=.72)
        self.assertEqual(gain[240], 1)
        self.assertAlmostEqual(gain[270], .64)
        np.testing.assert_allclose(gain[300:950], .28)
        self.assertTrue(np.all(np.diff(gain[949:1190]) > 0))
        np.testing.assert_array_equal(gain[1190:], 1)
        self.assertEqual(len(gain), 1500)

    def test_edges_silence_and_short_voice(self):
        for n in (1, 50, 480, 520):
            with self.subTest(n=n):
                silence = background_gain(n, 48000, depth=.72, voice=np.zeros(n))
                np.testing.assert_array_equal(silence, 1)
                active = background_gain(n, 48000, depth=.72, voice=np.ones(n))
                np.testing.assert_allclose(active, .28)
        voice = np.zeros(481)
        voice[-1] = 1
        gain = background_gain(481, 48000, depth=.5, voice=voice, attack_ms=0)
        np.testing.assert_array_equal(gain[:-1], 1)
        self.assertEqual(gain[-1], .5)
        np.testing.assert_array_equal(background_gain(10, 1000, depth=0, lines=[(0, .01)]), 1)

    def test_invalid_inputs(self):
        for values in ({"depth": 1.001}, {"depth": -1}, {"attack_ms": -1}, {"threshold": 1.2},
                       {"release_ms": float("nan")}, {"voice": np.ones(2)},
                       {"lines": [(0, 1)]}, {"lines": [(0.05, .05)]}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                background_gain(100, 1000, **dict({"lines": [], "depth": .5}, **values))
        for voice in (np.ones(99), np.ones((100, 2)), np.full(100, np.nan)):
            with self.assertRaises(ValueError):
                background_gain(100, 1000, depth=.5, voice=voice)

class Alignment(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.stage = self.root / "new"
        self.chunk = self.root / "audio/chunks/take.wav"
        self.chunk.parent.mkdir(parents=True)
        wavfile.write(self.chunk, 24000, np.ones(24000, dtype=np.float32))
        self.stamps = [("走", .15, .28), ("呀", .29, .43), ("走", .65, .76), ("呀", .78, .88)]
        modules = {
            "align_zh": SimpleNamespace(keep=str.isalnum, align=lambda *a, **kw: (self.stamps, 1)),
            "voice_metrics": SimpleNamespace(metrics=lambda *a, **kw: {"test": True}),
            "soundfile": SimpleNamespace(
                read=lambda path, **kw: wavfile.read(path)[::-1],
                write=lambda path, samples, rate: wavfile.write(path, rate, samples)),
        }
        self.enterContext(patch.dict(sys.modules, modules))

    def align(self, phrases):
        return audio.build_voice_and_align(
            self.root, [("take", "走呀，走呀", 0)], [(s, s, []) for s in phrases],
            pause_policy={"mode": "preserve_natural"}, output_dir=self.stage,
        )

    def test_repeated_phrase_and_staging(self):
        voice, _, cues, seek = self.align(["走呀", "走呀"])
        self.assertEqual(cues[1]["t0"], .61)
        self.assertEqual(cues[0]["t1"], .61)
        self.assertEqual(seek("走呀", 0), .15)
        self.assertEqual(Path(voice), self.stage / "voice_clean.wav")
        self.assertEqual({p.name for p in self.stage.iterdir()},
                         {"voice_clean.wav", "voice_metrics.json", "char_stamps.json"})
        self.assertEqual(list((self.root / "audio").rglob("*.wav")), [self.chunk])

    def test_missing_reused_or_empty_phrase_fails(self):
        with self.assertRaisesRegex(RuntimeError, "Cue phrase"):
            audio.build_voice_and_align(self.root, [], [("走呀", "走呀", [])], output_dir=self.stage)
        for phrases in (["走呀"] * 3, ["走呀", "来了"], ["……"], ["呀走", "走呀"]):
            with self.subTest(phrases=phrases), self.assertRaisesRegex(RuntimeError, "Cue phrase"):
                self.align(phrases)


class AudioMix(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "混音 验收"
        self.root.mkdir()
        self.voice = self.root / "speech.wav"
        self.bed = self.root / "noise.wav"
        self.master = self.root / "master.wav"
        self.stems = self.root / "stems"
        rng = np.random.default_rng(10)
        self.vo = np.zeros(144000, dtype=np.float32)
        for a, b in ((24000, 48000), (52800, 72000), (102000, 105000), (140000, 144000)):
            self.vo[a:b] = rng.normal(0, .07, b-a)
        self.noise = rng.normal(0, .04, (144000, 2)).astype(np.float32)
        wavfile.write(self.voice, 48000, self.vo)
        wavfile.write(self.bed, 48000, self.noise)
        self.cfg = dict(bgm_gain_db=0., duck_depth=.72, sfx_paradigm="none", bgm_style="none")

    def mix(self):
        return audio.synthesize_mix(self.voice, 3, [], [], self.master, audio_cfg=self.cfg,
                                    bgm_wav=self.bed, stem_dir=self.stems)

    def test_master_and_stems_follow_same_clock(self):
        level = self.mix()
        self.assertAlmostEqual(level, -14, delta=1.5)
        voice = audio._decode(self.stems / "voice.wav", 48000, 1)
        bed = audio.load_48k_stereo(self.stems / "music.wav")
        np.testing.assert_allclose(voice, self.vo * 10 ** (-1 / 20), atol=1e-7)
        np.testing.assert_allclose(bed[48000:52800], self.noise[48000:52800] * .28)
        np.testing.assert_array_equal(bed[96000], self.noise[96000])
        master = audio.load_48k_stereo(self.master)
        self.assertEqual(master.shape, (144000, 2))
        lag = np.argmax(correlate(master[:, 0], bed[:, 0] + voice)) - len(voice) + 1
        self.assertEqual(lag, 0)
        self.assertGreater(np.std(master[-200:, 0]), .005)

    def test_failed_master_preserves_prior_outputs(self):
        self.stems.mkdir()
        files = [self.master, *(self.stems / f"{k}.wav" for k in ("voice", "music", "sfx"))]
        for file in files:
            file.write_bytes(b"previous")
        with patch.object(audio, "_master", side_effect=OSError("write failed")), self.assertRaises(OSError):
            self.mix()
        for file in files:
            self.assertEqual(file.read_bytes(), b"previous")

    def test_missing_input_and_clobber_rejected(self):
        self.master = self.voice
        with self.assertRaises(ValueError):
            self.mix()
        self.master = self.root / "master.wav"
        self.voice = self.root / "missing.wav"
        with self.assertRaises(FileNotFoundError):
            self.mix()
        self.assertFalse(self.master.exists())


if __name__ == "__main__":
    unittest.main()
