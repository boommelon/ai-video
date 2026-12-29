"""Decode independent markers after explicit conversion, measured trims and assembly."""
import json
import subprocess
import sys
import unittest

from camera_engine import frames_at_rate
import studio
from test_production_media import MarkerFixture
from vibe_preview import digest


class TakeIngest(MarkerFixture, unittest.TestCase):
    def cli(self, *args, error=None):
        cmd = [sys.executable, studio.__file__, self.root, "production", *args]
        result = subprocess.run(cmd, capture_output=True, encoding="utf-8")
        if error is not None:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_protected_source_survives_frame_drop_and_real_assembly(self):
        sha = digest(self.source)
        options = ("ingest", self.source.name, "--fps", "12", "--size", "36", "64",
                   "--from-fps", "24", "--out", "out/回片.mp4")
        self.cli(*options, "--pin", "0", "1", error="cannot preserve")
        self.assertFalse((self.root/"out/回片.mp4").exists())
        result = self.cli(*options, "--pin", "1", "5")
        self.assertEqual((result["dropped"],result["frames"]), (3,3))
        receipt = studio.read_json(self.root/result["receipt"])
        self.assertEqual(receipt["source_ordinals"], [1,2,5])
        self.assertEqual(receipt["pins"][1], {"source":5, "start":2, "stop_exclusive":3})
        self.assertEqual(receipt["sha256"], digest(self.root/result["picture"]))
        self.assertEqual(digest(self.source), sha)
        self.cli(*options, error="already exists")

        timeline = dict(fps=12, durationFrames=2, segments=[dict(t=0, id="hold", label="marker")],
                        events={"signal":1/12})
        studio.write_json(self.root/"timeline.json", timeline)
        self.cli("init", "--timeline", "timeline.json", "--aspect", "9:16", "--handles", "0", "0")
        path = self.root/"production.json"
        spec = studio.read_json(path)
        spec["backends"]["manual"] = dict(revision="1", fps=[12], aspects=["9:16"],
                                           controls=[], durations_s=[.25])
        spec["shots"]["hold"]["backend"] = "manual"
        studio.write_json(path, spec)
        claimed = self.cli("claim", "hold")
        self.assertEqual(claimed["request"]["capture"]["duration_frames"], 3)
        accepted = self.cli("accept", claimed["job"], result["picture"], "--note", "white marker",
                            "--match", "signal", "2")
        self.assertEqual(accepted["media"]["start"], 1)
        self.cli("picture", "--size", "36", "64", "--out", "out/selected.mp4")
        with frames_at_rate(self.root/"out/selected.mp4", (36,64), 12, native_start=0) as read:
            for expected in (110,240):
                frame = read()
                self.assertAlmostEqual(frame.getpixel((18,32))[0], expected, delta=8)
                self.assertLess(frame.getpixel((18,5))[0], 40)
            self.assertIsNone(read())
        self.cli("revise", claimed["job"], "--match", "signal", "1", "--note", "use middle marker")
        status = self.cli("plan")
        self.assertEqual((status["attempts"], status["shots"][0]["media"]["start"]), (1,0))

    def test_invalid_native_rate_and_untouched_source(self):
        self.cli("ingest", self.source.name, "--fps", "24", "--from-fps", "30",
                 "--size", "64", "36", "--out", "bad.mp4", error="fps")
        self.assertFalse((self.root/"bad.ingest.json").exists())
        self.assertFalse((self.root/"bad.mp4").exists())
        self.assertTrue(self.source.is_file())

    def test_every_repeated_sample_is_the_expected_native_frame(self):
        self.cli("ingest", self.source.name, "--fps", "36", "--from-fps", "24",
                 "--size", "64", "36", "--out", "rate.mp4")
        values = [16,16,65,110,110,153,194,194,240]
        with frames_at_rate(self.root/"rate.mp4", self.size, 36, native_start=0) as read:
            for expected in values:
                self.assertAlmostEqual(read().getpixel((20,20))[0], expected, delta=8)
            self.assertIsNone(read())


if __name__ == "__main__":
    unittest.main()
