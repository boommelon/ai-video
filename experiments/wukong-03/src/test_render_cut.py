"""Tests with generated calibration clips and noise. No historical media needed."""

import json
import os
import subprocess
import sys
import unittest
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cv2
import numpy as np
from scipy.io import wavfile

import render_cut as render
from cuts import CONTACT, plan, variant


def source(path, size="90x160", count=100, rate=24, flash=None):
    marker = "" if flash is None else f",drawbox=color=white:t=fill:enable='eq(n,{flash})'"
    subprocess.run(
        [
            render.FF,
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=color=navy:size={size}:rate={rate},drawbox=10:42:62:8:orange:fill{marker}",
            "-frames:v",
            str(count),
            "-threads",
            "1",
            "-y",
            path,
        ],
        check=True,
    )


class PictureTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory(prefix="出招 test "))))
        Path("raw").mkdir()

    def test_no_asset_reads_on_import_and_reusable_audio_clock(self):
        import drop

        self.assertFalse(Path("env.npy").exists())
        self.assertEqual(len(drop.envelope(np.zeros(97), 35, 135)), 2)
        import foley
        import mix
        import rock

        def impulse(*_):
            return np.r_[1.0, np.zeros(499)]

        for script, short in [(mix, False), (rock, True)]:
            cut = plan(short)
            with (
                patch.object(foley, "sample", impulse),
                patch.object(script, "unique"),
                patch.object(script, "read", return_value=np.zeros((48000 * 30, 2))),
            ):
                file = script.build(cut)
            rate, track = wavfile.read(file)
            self.assertEqual((rate, len(track)), (48000, 2000 * cut.frames))
            t = cut.anchors[0] * 2000
            self.assertGreater(abs(track[t]).max(), 0.5)
            self.assertLess(abs(track[t - 1]).max(), 0.05)

    def test_contact_is_not_painted_over(self):
        image = np.full((1920, 1080, 3), 12, np.uint8)
        for pos in ((0.23, 0.37), (0.9999, 0.9999), (0, 0)):
            x, y = render.point(image, pos)
            image[y, x] = (20, 70, 140)
            for offset in (0, 1):
                ink = render.impact(image, offset, pos)
                self.assertTrue(np.array_equal(ink[y, x], image[y, x]))
                self.assertFalse(np.array_equal(ink, image))
            self.assertTrue(np.array_equal(render.zoom(image, 1.04, pos)[y, x], image[y, x]))

    def test_sparse_study_uses_source_indices_and_own_proof(self):
        cut = plan(study=True)
        selected = [row for row in cut.samples() if row[0].source == "hood_study" and row[2] in (20, 33)]
        frames = ((str(j), 4, j, False) for j in range(49))
        with patch("hood_study.study", return_value=frames):
            self.assertEqual([image for _, image in render.decode(selected)], ["20", "33"])
        self.assertNotEqual(render.proof_dir(cut), render.proof_dir(plan()))

    def test_preflight_does_not_trust_nominal_fps_or_count(self):
        # A nominal 24 fps, 100-frame clip can still have a bad presentation clock.
        with patch.object(render, "capture") as capture:
            capture.return_value.__enter__.return_value.get.side_effect = {
                cv2.CAP_PROP_FPS: 24,
                cv2.CAP_PROP_FRAME_COUNT: 100,
                cv2.CAP_PROP_FRAME_WIDTH: 90,
                cv2.CAP_PROP_FRAME_HEIGHT: 160,
            }.get
            lines = [f"[showinfo] n: {i} pts: {round(i * 1e6 / 24)} sar:1/1 s:90x160" for i in range(100)]
            for log, error in [
                (lines[:96], "need 97 frames, decoded 96"),
                ([*lines[:48], lines[48].replace("2000000", "2020000"), *lines[49:]], "F48"),
            ]:
                with (
                    patch("action_select_media._decode", return_value="\n".join(log).encode()),
                    self.assertRaisesRegex(ValueError, error),
                ):
                    render.preflight(plan(), {"raw_s3"})

    def test_mix_must_cover_the_exact_edit(self):
        # Both versions have a contact before five seconds. Testing that peak
        # alone would allow a five-second WAV padded with a silent ending.
        for short in (False, True):
            cut = plan(short)
            n = cut.frames * 2000
            for rate, shape in [(48000, (240000, 2)), (48000, (n + 1, 2)), (48000, (n,)), (44100, (n, 2))]:
                with (
                    patch.object(wavfile, "read", return_value=(rate, np.empty(shape, dtype="int16"))),
                    self.assertRaisesRegex(ValueError, f"expected {n} stereo samples"),
                ):
                    render.check_mix(cut, Path("fixture.wav"))

    def test_wrong_versions_and_incomplete_proof_do_not_pass(self):
        from dataclasses import replace

        cut, _ = variant(plan(True), rescue=[("raw_s4", 4)])
        other, _ = variant(plan(True), rescue=[("raw_s4", 6)])
        self.assertEqual(cut.summary(), other.summary())
        proof = render.proof_dir(cut)
        folder = Path("out")
        proof.mkdir()
        folder.mkdir()
        for i in range(1, 5):
            Path(f"raw/raw_s{i}.mp4").write_bytes(b"source")
        mix = Path("approved.wav")
        mix.write_bytes(b"fixture")
        prefix = "short_rescue_"
        receipt = render.Receipt(cut, CONTACT, False, prefix, folder, mix)
        rows = {}
        for path in receipt.pair:
            path.write_bytes(path.name.encode())
            rows[str(path)] = {"sha256": render.digest(path), "reference_sha256": render.digest(mix)}
        for suffix in (
            "events.json",
            "trace.json",
            "timeline.json",
            "levels.json",
            "final.mp3",
            "final_sheet.jpg",
            "impact_zoom.jpg",
        ):
            (proof / (prefix + suffix)).write_bytes(b"fixture")
        inputs = render.source_hashes(cut)
        receipt.seal(inputs, render.digest(mix), rows)
        for change in ({"cut": other}, {"contact": (0.0, 0.0)}, {"clean": True}):
            with self.assertRaisesRegex(ValueError, "different edit"):
                replace(receipt, **change).verify()
        for path in [
            Path("raw/raw_s3.mp4"),
            mix,
            *receipt.pair,
            proof / (prefix + "events.json"),
            proof / (prefix + "final_sheet.jpg"),
        ]:
            original = path.read_bytes()
            path.write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "changed"):
                receipt.verify()
            path.write_bytes(original)
        with (
            patch("cut_receipt.check_mix"),
            patch("cut_receipt.verify_pair", return_value={Path(k): v for k, v in rows.items()}) as verify,
        ):
            self.assertTrue(receipt.verify()["verified"])
            verify.assert_called_once_with(*receipt.pair, 222, 24, times=[4.0], reference=mix)
        first = receipt.path.read_bytes()
        Path("raw/raw_s2.mp4").write_bytes(b"swapped during render")
        with self.assertRaisesRegex(ValueError, "changed during render"):
            receipt.seal(inputs, render.digest(mix), rows)
        self.assertEqual(receipt.path.read_bytes(), first)

    def test_review_and_seal_must_finish_before_replacement(self):
        cut = plan(True)
        mix, folder, prefix = Path("approved.wav"), Path("out"), "short_"
        mix.write_bytes(b"approved")
        for i in range(1, 5):
            Path(f"raw/raw_s{i}.mp4").write_bytes(b"source")
        receipt = render.Receipt(cut, CONTACT, False, prefix, folder, mix)
        previous = [*receipt.outputs, receipt.path]
        for path in previous:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"old")

        def export(picture, mix, n, fps, *, folder, proof, prefix, times):
            rows = {}
            for dest in receipt.pair:
                movie = folder / dest.name
                movie.write_bytes(b"new")
                rows[str(movie)] = {"sha256": render.digest(movie), "reference_sha256": render.digest(mix)}
            for suffix in ("levels.json", "final.mp3"):
                (proof / (prefix + suffix)).write_bytes(b"new")
            return rows

        write = cv2.imwrite
        source = Path("raw/raw_s3.mp4")

        def chart(path, image, options):
            self.assertTrue(all(p.read_bytes() == b"old" for p in previous))
            if path.endswith("impact_zoom.jpg"):
                if failure == "chart":
                    return False
                if failure == "source":
                    source.write_bytes(b"changed")
            return write(path, image, options)

        # Use the real timeline, sheets, receipt and publication with tiny stand-ins for video I/O.
        tile = np.zeros((8, 8, 3), np.uint8)
        with (
            patch.object(render, "check_mix"),
            patch.object(render, "decode", return_value=()),
            patch.object(render.subprocess, "Popen") as process,
            patch.object(render, "export_cut", export),
            patch.object(render, "capture") as capture,
            patch.object(render, "thumbnail", return_value=tile),
            patch.object(cv2, "imwrite", chart),
        ):
            process.return_value.__enter__.return_value.returncode = 0
            capture.return_value.__enter__.return_value.read.return_value = (True, tile)
            inputs = render.source_hashes(cut)
            for failure, error, reason in [
                ("chart", OSError, "cannot write"),
                ("source", ValueError, "changed during render"),
            ]:
                with self.subTest(failure=failure), self.assertRaisesRegex(error, reason):
                    render.encode(cut, CONTACT, prefix, mix, folder, {}, inputs=inputs)
                self.assertTrue(all(p.read_bytes() == b"old" for p in previous))
            source.write_bytes(b"source")
            failure = None
            render.encode(cut, CONTACT, prefix, mix, folder, {}, inputs=inputs)
        self.assertTrue(all(p.read_bytes() != b"old" for p in previous))
        self.assertEqual(json.loads(receipt.path.read_text())["files"], receipt.files())
        self.assertEqual(set(folder.iterdir()) | set(receipt.proof.iterdir()), set(previous))

    def test_preflight_and_compare(self):
        target = Path("raw/raw_s3.mp4")
        for kwargs, message in [
            ({"count": 10}, "need 97"),
            ({"rate": 30}, "expected 24"),
            ({"size": "1080x1440", "count": 1}, "crop to 9:16"),
        ]:
            source(target, **kwargs)
            with self.assertRaisesRegex(ValueError, message):
                render.preflight(plan(), {"raw_s3"})
        source(target, count=11)  # Enough to review impact, too short for a full cut.
        source("raw/raw_s2.mp4")
        render.compare(plan(), (0.7, 0.3), "")
        self.assertEqual(cv2.imread("proof/compare.jpg").shape[:2], (864, 1944))
        self.assertFalse(Path("out").exists())

    def test_same_output_frame_uses_two_distinct_source_samples(self):
        source("raw/raw_s2.mp4")
        source("raw/raw_s3.mp4", count=11, flash=3)
        source("raw/raw_s4.mp4", count=6, flash=4)
        cmd = [sys.executable, str(Path(__file__).with_name("short.py"))]
        subprocess.run(cmd + ["--compare", "--readable", "--rescue", "raw_s4", "4"], check=True)
        first = cv2.imread("proof/short_readable_rescue_compare.jpg")
        second = cv2.imread("proof/short_readable_rescue_compare_2.jpg")
        self.assertEqual(first.shape[:2], (1296, 1944))
        self.assertEqual(second.shape[:2], (1296, 1215))
        # F101 is the 8th tile. F166 is the last. Only the new selections are white.
        for sheet in (first, second):
            rows = np.vsplit(sheet, 3)
            for row in rows[:2]:
                self.assertLess(row[220, -100].mean(), 85)
            self.assertGreater(rows[-1][220, -100].mean(), 240)
        # Clean rows remove the ink on F96, even though all versions took source F0.
        base, clean, new = np.vsplit(first[:, 2 * 243 : 3 * 243], 3)
        self.assertGreater(cv2.absdiff(base[50:], clean[50:]).mean(), 15)
        self.assertLess(cv2.absdiff(clean[50:], new[50:]).mean(), 1)
        self.assertFalse(Path("out").exists())

    @unittest.skipUnless(os.getenv("TEST_FULL_CUT") == "1", "set TEST_FULL_CUT=1 for alternate export")
    def test_rescued_frames_in_master_and_preview(self):
        for n in range(1, 5):
            source(f"raw/raw_s{n}.mp4", flash={3: 3, 4: 4}.get(n))
        cut = plan(True)
        pcm = np.random.default_rng(0).normal(0, 0.05, (cut.frames * 2000, 2))
        start = cut.anchors[0] * 2000
        pcm[start : start + 480] *= 3
        wavfile.write("test mix.wav", 48000, pcm.astype("float32"))
        cmd = [
            sys.executable,
            str(Path(__file__).with_name("short.py")),
            "--readable",
            "--rescue",
            "raw_s4",
            "4",
        ]
        doc = json.loads(subprocess.check_output(cmd + ["--plan"]))
        subprocess.run(cmd + ["--mix", "test mix.wav"], check=True)
        prefix = doc["prefix"]
        verify = cmd + ["--verify", "--mix", "test mix.wav"]
        self.assertTrue(json.loads(subprocess.check_output(verify))["verified"])
        stale = subprocess.run(verify + ["--hit-source", "1"], check=False, capture_output=True)
        self.assertEqual(stale.returncode, 2)
        self.assertIn(b"different edit", stale.stderr)
        self.assertEqual(doc, json.loads(Path(f"proof/{prefix}events.json").read_text()))
        for name in ("master", "preview"):
            with render.capture(f"out/{prefix}{name}.mp4") as video:
                flash = []
                for i in range(cut.frames):
                    ok, image = video.read()
                    self.assertTrue(ok)
                    if image.mean() > 220:
                        flash.append(i)
                self.assertEqual(flash, [101, 166])
                self.assertFalse(video.grab())
            self.assertFalse(Path(f"out/short_{name}.mp4").exists())
        print(prefix, json.loads(Path(f"proof/{prefix}levels.json").read_text()))

    @unittest.skipUnless(os.getenv("TEST_FULL_CUT") == "1", "set TEST_FULL_CUT=1 for both 1080p exports")
    def test_real_dual_exports(self):
        for n in range(1, 5):
            source(f"raw/raw_s{n}.mp4")
        for short, name, prefix in [(False, "finish.py", ""), (True, "short.py", "short_")]:
            cut = plan(short)
            pcm = np.random.default_rng(0).normal(0, 0.05, (cut.frames * 2000, 2))
            start = cut.anchors[0] * 2000
            pcm[start : start + 480] *= 3
            wavfile.write("test mix.wav", 48000, pcm.astype("float32"))
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name(name)),
                    "--mix",
                    "test mix.wav",
                    "--keep",
                    "raw_s3",
                    "0",
                ],
                check=True,
            )
            levels = json.loads(Path(f"proof/{prefix}levels.json").read_text())
            self.assertEqual(levels["preview"]["picture"]["frames"], cut.frames)
            events = json.loads(Path(f"proof/{prefix}events.json").read_text())
            self.assertEqual(events["anchors"], cut.anchors)
            print(prefix or "full", levels)


if __name__ == "__main__":
    unittest.main()
