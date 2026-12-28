"""Run with TEST_FULL_CUT=1 to include real 1080p export and a one-frame-short draft."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import foley

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC.parents[2] / "_lib"))
import canvas_delivery as delivery


def seal(video, trace):
    pair = {
        "picture_sha256": delivery.fingerprint(video),
        "trace_sha256": delivery.fingerprint(trace),
        "beats": foley.check.BEATS,
    }
    video.with_suffix(".pair.json").write_text(json.dumps(pair), encoding="utf-8")


class FoleyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Blocking and final share the same motion (see test_motion.py).
        cls.trace = json.loads(
            subprocess.check_output(["node", str(SRC / "motion.js"), "--blocking"])
        )
        cls.pcm, cls.events = foley.synthesize(cls.trace)

    def test_action_clock_and_distinct_attacks(self):
        self.assertEqual(self.pcm.shape, (384000, 2))
        self.assertLess(np.max(np.abs(self.pcm)), 1)
        self.assertEqual(self.events["anchors"], [36, 108, 123, 144, 153, 162])
        self.assertEqual(
            [r["sample"] for r in self.events["contacts"]],
            [f * 2000 for f in self.events["anchors"]],
        )
        self.assertEqual([self.events["compression"], self.events["counter"]], [111, 119])
        self.assertEqual(self.events["contacts"][1]["pan"], self.trace[108]["screen"][0])
        self.assertEqual(len(self.events["mix_peaks"]), 6)
        self.assertTrue(all(abs(r["offset_ms"]) <= 15 for r in self.events["mix_peaks"]))

    def test_shift_and_mute_are_detected(self):
        with self.assertRaisesRegex(ValueError, "displaced"):
            delivery.event_peaks(np.roll(self.pcm, 2000, axis=0), [4.5], 15)
        muted = self.pcm.copy()
        muted[210000:222000] = 0
        with self.assertRaisesRegex(ValueError, "no distinct peak"):
            delivery.event_peaks(muted, [4.5], 15)

    def test_motion_changes_sound_between_events(self):
        # A different exit path changes the receding air, not the previous strike.
        moved = [row.copy() for row in self.trace]
        for row in moved[126:132]:
            row["screen"] = [0.7, *row["screen"][1:]]

        def air(trace):
            return foley.movement(
                np.random.default_rng(42),
                trace,
                np.clip([r["screen"][0] for r in trace], -0.82, 0.82),
            )

        a, b = air(self.trace), air(moved)
        np.testing.assert_array_equal(a[: 125 * 2000], b[: 125 * 2000])
        self.assertGreater(np.max(np.abs(a - b)), 0.1)
        with self.assertRaisesRegex(ValueError, "frames"):
            foley.synthesize(self.trace[:-1])

    def test_reject_mismatched_pair_and_protect_existing_output(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            video, trace, out = folder / "hd.mp4", folder / "hd.json", folder / "take"
            video.write_bytes(b"fixture")
            trace.write_text("[]")
            seal(video, trace)
            trace.write_text("[1]")
            with self.assertRaisesRegex(ValueError, "motion trace"):
                foley.build(trace, out, video)
            seal(video, trace)
            manifest = video.with_suffix(".pair.json")
            packet = json.loads(manifest.read_text())
            packet["beats"]["gates"][0] += 1
            manifest.write_text(json.dumps(packet))
            with self.assertRaisesRegex(ValueError, "action clock"):
                foley.build(trace, out, video)
            seal(video, trace)
            video.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "picture"):
                foley.build(trace, out, video)
            self.assertFalse(out.exists())
            out.mkdir()
            with self.assertRaisesRegex(ValueError, "new take"):
                foley.build(trace, out)

    def test_locked_preview_preserves_entire_hd_delivery(self):
        import export
        from contextlib import chdir
        from unittest.mock import patch
        names = ["master.mp4","master-level.json","preview.mp4","preview-level.json",
                 "preview.mp3","control.mp4"]
        move = Path.replace
        def fail(src,dst):
            if dst == Path("preview.mp4"):
                raise PermissionError("locked")
            return move(src,dst)
        def pair(video,mix,master,preview,*args):
            for path in (master,preview):
                path.write_bytes(b"new")
            return {str(p):dict(lufs=-14,tp=-2,bytes=3) for p in (master,preview)}
        with TemporaryDirectory() as folder, chdir(folder):
            for n in names:
                Path(n).write_bytes(b"old")
            with (patch.object(export, "export_pair", pair),
                  patch.object(export, "run", lambda *a: Path(a[-1]).write_bytes(b"new")),
                  patch.object(Path, "replace", fail), self.assertRaises(PermissionError)):
                export.finish("hd",Path("fixture.wav"),replace=True)
            self.assertEqual([Path(n).read_bytes() for n in names],[b"old"]*6)

    @unittest.skipUnless(os.getenv("TEST_FULL_CUT") == "1", "real dual export")
    def test_pair_and_short_draft(self):
        with TemporaryDirectory(prefix="动作 02 ") as d:
            folder = Path(d)
            video, trace, out = folder / "hd.mp4", folder / "hd.json", folder / "take"
            trace.write_text(json.dumps(self.trace), encoding="utf-8")
            # One white frame per anchor. No episode artwork or production audio.
            flashes = "+".join(f"eq(n,{f})" for f in self.events["anchors"])
            delivery.run(
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=1080x1920:r=24:d=8",
                "-vf",
                f"drawbox=c=white:t=fill:enable='{flashes}'",
                "-c:v",
                "libx264",
                "-threads",
                1,
                "-preset",
                "ultrafast",
                video,
            )
            seal(video, trace)
            subprocess.run(
                [sys.executable, str(SRC / "foley.py"), trace, "--video", video, "--out", out],
                check=True,
            )
            events = json.loads((out / "events.json").read_text())
            levels = json.loads((out / "levels.json").read_text())
            self.assertEqual(events["trace_sha256"], delivery.fingerprint(trace))
            self.assertEqual(levels["preview"]["picture"]["frames"], 192)
            for name, row in levels.items():
                self.assertEqual(len(row["peaks"]), 6)
                self.assertEqual(len(row["matches"]), 6)
                self.assertEqual(row["reference_sha256"], events["mix_sha256"])
                # Locate the flashes in each decoded file rather than trusting the timestamps.
                raw = delivery.run(
                    "-i",
                    out / f"{name}.mp4",
                    "-an",
                    "-vf",
                    "scale=2:2:flags=area",
                    "-pix_fmt",
                    "gray",
                    "-f",
                    "rawvideo",
                    "-",
                ).stdout
                brightness = np.frombuffer(raw, dtype=np.uint8).reshape(192, 4).mean(axis=1)
                self.assertEqual(np.flatnonzero(brightness > 220).tolist(), events["anchors"])
                print(name, row["LUFS"], row["dBTP"], row["bytes"], row["peaks"], flush=True)
            # Old exporter returned 0 on this shortened file and a full 8 s mix.
            delivery.run(
                "-i",
                video,
                "-vf",
                "scale=180:320",
                "-frames:v",
                191,
                "-threads",
                1,
                folder / "short.mp4",
            )
            bad = subprocess.run(
                [sys.executable, str(SRC / "export.py"), "short", "--mix", out / "foley.wav"],
                check=False,
                cwd=folder,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("frame count or PTS mismatch", bad.stderr)
            self.assertFalse((folder / "draft.mp4").exists())


if __name__ == "__main__":
    unittest.main()
