"""Frame and sound markers across two discontinuous selections, no external media."""
import json
import subprocess
import sys
import unittest
import wave

import numpy as np

from camera_engine import frames_at_rate
from canvas_delivery import decode, run
from test_production_media import MarkerFixture
import studio


class RecutMedia(MarkerFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.mix = self.root / "mix.wav"
        # Six picture frames. Use noise bursts, not a music or voice track.
        self.pcm = np.zeros((12000, 2), dtype="<i2")
        rng = np.random.default_rng(4)
        for center, channel in [(1000, 0), (9000, 1)]:
            self.pcm[center-120:center+120,channel] = rng.integers(-12000,12000,240)
        self.write_audio(self.pcm)
        self.doc = dict(fps=24, durationFrames=6, events=dict(contact=4/24),
                        dialogue=[dict(id=name, text=name, start_s=f/24, end_s=(f+2)/24)
                                  for f,name in [(0,"left"), (2,"middle"), (4,"right")]])
        studio.write_json(self.root/"src/timeline.json", self.doc)

    def write_audio(self, pcm):
        with wave.open(str(self.mix), "wb") as dst:
            dst.setparams((2, 2, 48000, 0, "NONE", ""))
            dst.writeframes(pcm.tobytes())

    def export(self, name, *args, error=None):
        cmd = [sys.executable, studio.__file__, self.root, "recut", "--cues", "right", "left",
               "--out", name, *args]
        result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            self.assertFalse(list((self.root/name).glob("*")))
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

    def test_real_clock_for_external_mix_and_embedded_audio(self):
        embedded = self.root / "master.mp4"
        run("-i", self.source, "-i", self.mix, "-c:v", "copy", "-c:a", "aac",
            "-movie_timescale", 48000, embedded)
        for name, args in [("mix", ("--video", self.source.name, "--mix", self.mix.name)),
                           ("embedded", ("--video", embedded.name))]:
            with self.subTest(name=name):
                result = self.export(name, *args)
                self.assertEqual(result["media"]["samples"], 8000)
                movie = self.root/name/"recut.mp4"
                edit = studio.read_json(self.root/name/"timeline.json")
                self.assertEqual(edit["events"]["contact"], 0)
                with frames_at_rate(movie, self.size, 24, native_start=0) as read:
                    for expected in (194,240,16,65):
                        self.assertAlmostEqual(read().getpixel((20,20))[0], expected, delta=8)
                    self.assertIsNone(read())
                pcm = decode(movie)[:8000]
                for channel, pos in [(1, 1000), (0, 5000)]:
                    peak = np.argmax(np.abs(pcm[:,channel]))
                    self.assertLess(abs(peak-pos), 150)
                    self.assertGreater(abs(pcm[peak,channel]), .05)

    def test_missing_or_short_audio_cannot_silently_publish(self):
        self.export("missing", "--video", self.source.name, error="--silent")
        self.write_audio(self.pcm[:-1])
        self.export("short", "--video", self.source.name, "--mix", self.mix.name, error="short mix")
        self.assertEqual(self.export("mute", "--video", self.source.name, "--silent")["frames"], 4)
        studio.write_json(self.root/"src/timeline.json", dict(self.doc, durationFrames=7))
        self.export("wrong", "--video", self.source.name, "--silent", error="requires 7")


if __name__ == "__main__":
    unittest.main()
