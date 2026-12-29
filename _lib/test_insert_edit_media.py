"""Decode tiny, original switch/lamp markers and stereo effects after Studio export."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import wave

import numpy as np

from camera_engine import frames_at_rate
from canvas_delivery import decode, run
from captions import webvtt
from edit_map import compile_edit
from media_tools import find_ffmpeg
from test_insert_edit import CUT, DOC, REVEAL, ROOT, TAKE, inserts
from vibe_preview import digest, encoded


def write_clip(path, frames, fps):
    _, h, w = frames.shape
    subprocess.run([find_ffmpeg(), "-nostdin", "-v", "error", "-filter_threads", "1", "-f", "rawvideo",
                    "-pix_fmt", "gray", "-s", f"{w}x{h}", "-framerate", str(fps), "-i", "pipe:0",
                    "-threads", "1", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", path],
                   input=frames.tobytes(), check=True)


def markers(path, size, backup):
    # Seven frame-index bits, then source, defect, switch contact and result.
    w, h = size
    frames = np.zeros((30 if backup else 72, h, w), dtype=np.uint8)
    for i, frame in enumerate(frames):
        bits = [i >> b & 1 for b in range(7)]
        bits += [backup, not backup and (22 <= i < 27 or 36 <= i < 38),
                 i == (13 if backup else 32), not backup and i >= 32]
        for k, bit in enumerate(bits):
            x, y = k % 4 * 12, k // 4 * 12
            frame[y:y+12, x:x+12] = 230 if bit else 20
    write_clip(path, frames, 24)


class InsertMedia(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="替换 ")))
        self.master = self.root/"master.mp4"
        self.backup = self.root/TAKE["file"]
        self.mix = self.root/"mix.wav"
        (self.root/"src").mkdir()
        (self.root/"src/timeline.json").write_bytes(encoded(DOC))

    def sources(self, size):
        self.size = size
        markers(self.master, size, False)
        markers(self.backup, size, True)
        # Uninterrupted noise across the dialogue and both cuts, plus isolated clicks.
        pcm = np.zeros((144000, 2), dtype="<i2")
        pcm[24000:120000, 1] = np.random.default_rng(7).integers(-2400, 2400, 96000)
        pcm[64000, 0] = 30000
        pcm[46000, 1] = -26000
        self.pcm = pcm
        self.write_mix(pcm)

    def write_mix(self, pcm):
        with wave.open(str(self.mix), "wb") as out:
            out.setparams((2, 2, 48000, 0, "NONE", ""))
            out.writeframes(pcm.tobytes())

    def cli(self, spec, *args, error=None):
        (self.root/"spec.json").write_bytes(encoded(spec))
        cmd = [sys.executable, ROOT/"_lib/studio.py", self.root, "recut", "--inserts", "spec.json", *args]
        proc = subprocess.run(cmd, capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(error, proc.stderr)
            self.assertFalse(list((self.root/"failed").glob("*")))
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def verify(self, name, expected, result_frame, contact=32):
        folder = self.root/name
        movie = folder/"recut.mp4"
        report = json.loads((folder/"recut.json").read_bytes())
        self.assertEqual(inserts(report), expected)
        self.assertEqual(json.loads((folder/"timeline.json").read_bytes()), DOC)
        self.assertEqual((folder/"captions.vtt").read_text(encoding="utf-8"), webvtt(DOC))
        for file, sha in report["outputs"].items():
            self.assertEqual(digest(folder/file), sha)
        touches, lit = [], []
        with frames_at_rate(movie, self.size, 24, native_start=0) as read:
            for f in range(72):
                im = read()
                bits = [im.getpixel((k%4*12+6, k//4*12+6))[0] > 128 for k in range(11)]
                native = sum(v << i for i, v in enumerate(bits[:7]))
                src = next((c+f-a for a,b,c,_ in expected if a <= f < b), None)
                self.assertEqual((bits[7], native), (src is not None, f if src is None else src))
                self.assertFalse(bits[8], f"bad F{f}")
                if bits[9]:
                    touches.append(f)
                if bits[10]:
                    lit.append(f)
            self.assertIsNone(read())
        self.assertEqual(touches, [contact])
        self.assertEqual(lit[0], result_frame)
        if report["media"]["audio"] != "silent":
            self.assertEqual(report["media"]["samples"], 144000)
            audio = decode(movie)[:144000]
            self.assertEqual(audio.shape, (144000,2))
            for ch, sample in enumerate((64000,46000)):
                self.assertEqual(int(np.argmax(abs(audio[:,ch]))), sample)
            # A dropped or shifted block at either picture seam breaks correlation.
            for f in range(12,60):
                span = slice(2000*f, 2000*(f+1))
                self.assertGreater(np.corrcoef(self.pcm[span,1], audio[span,1])[0,1], .72)
        return movie

    def test_three_frame_correction_and_locked_mix(self):
        self.sources((96,54))
        args = ["--video", self.master.name]
        self.cli(dict(inserts=[dict(CUT, source_frame=10)]), *args, "--silent", "--out", "late")
        self.verify("late", [(22,38,0,16)], 38, contact=35)
        spec = dict(inserts=[dict(CUT, sha256=digest(self.backup))])
        args += ["--mix", self.mix.name]
        preview = self.cli(spec, *args)
        result = self.cli(spec, *args, "--out", "fixed", "--expect-plan", preview["plan_sha256"])
        self.assertEqual(result["picture"], preview["picture"])
        self.assertEqual(result["inputs"][self.backup.name], digest(self.backup))
        self.verify("fixed", [(22,38,3,19)], 38)
        # A changed mix with exactly the same sample count must invalidate the preview.
        self.mix.write_bytes(self.mix.read_bytes()[:-2] + b"\x01\x00")
        self.cli(spec, *args, "--out", "failed", "--expect-plan", preview["plan_sha256"], error="changed")

    def test_both_reveals_with_embedded_audio(self):
        self.sources((54,96))
        src = self.root/"embedded.mp4"
        run("-i", self.master, "-i", self.mix, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movie_timescale", 48000, src)

        def aac(path):
            return run("-v", "error", "-i", path, "-map", "0:a:0", "-c:a", "copy", "-f", "adts", "-").stdout

        for mode, first, expected in [("sync",32,[(22,30,3,11),(36,44,17,25)]), ("delay",38,[(22,38,3,19)])]:
            with self.subTest(mode=mode):
                report = self.cli(dict(reveal=dict(REVEAL, mode=mode)), "--video", src.name, "--out", mode)
                self.assertTrue(report["media"]["audio_copy"])
                self.assertEqual(report["reveal"]["first_visible"], first)
                self.assertEqual(aac(self.verify(mode, expected, first)), aac(src))

    def test_real_30fps_clocks_with_calibration_media(self):
        for name, path, target, point, size in [
            ("explain", "010-whiteboard-euler/src/timeline.json", dict(frame=302), 302, (64,36)),
            ("dialogue", "b-vibe/b006-on-the-way/timeline_plan_v2.json", dict(event="umbrella_open"), 5, (36,64)),
        ]:
            doc = json.loads((ROOT/path).read_bytes())
            edit = compile_edit(doc)
            count = edit["frames"]
            self.assertEqual(edit["fps"], 30)
            (self.root/"src/timeline.json").write_bytes(encoded(doc))
            master = self.root/f"{name}.mp4"
            write_clip(master, np.full((count, *size[::-1]), 22, dtype=np.uint8), 30)
            take = np.full((16, *size[::-1]), 105, dtype=np.uint8)
            take[7] = 230
            write_clip(self.root/f"{name}-take.mp4", take, 30)
            pcm = np.zeros((count*1600, 2), dtype="<i2")
            pcm[point*1600, 0] = 30000
            self.write_mix(pcm)
            row = dict(file=f"{name}-take.mp4", source_frame=7, before=2, after=3, **target)
            result = self.cli(dict(inserts=[row]), "--video", master.name, "--mix", self.mix.name, "--out", name)
            out = self.root/name
            self.assertEqual(inserts(result), [(point-2,point+4,5,11)])
            self.assertEqual(compile_edit(json.loads((out/"timeline.json").read_bytes())), edit)
            self.assertEqual((out/"captions.vtt").read_text(encoding="utf-8"), webvtt(doc))
            self.assertEqual(np.argmax(abs(decode(out/"recut.mp4")[:,0])), point*1600)
            with frames_at_rate(out/"recut.mp4", size, 30, native_start=0) as read:
                values = [read().getpixel((10,10))[0] for _ in range(count)]
                self.assertIsNone(read())
            self.assertEqual(np.argmax(values), point)
            self.assertEqual([i for i,v in enumerate(values) if v > 75], list(range(point-2,point+4)))

    def test_failures_leave_no_partial_edit(self):
        self.sources((96,54))
        args = ["--out", "failed", "--video", self.master.name, "--silent"]
        alias = self.root/"alias.mp4"
        alias.write_bytes(self.backup.read_bytes())
        other = dict(file=alias.name, frame=49, source_frame=18, before=0, after=0)
        for rows, error in [([CUT, other], "replay"), ([dict(CUT, sha256="0"*64)], "mismatch"),
                            ([dict(CUT, file=self.master.name)], "matches master"),
                            ([dict(CUT, source_frame=25)], "source ends"),
                            ([dict(CUT, source_frames=31)], "count changed")]:
            self.cli(dict(inserts=rows), *args, error=error)
        link = self.root/"outside"
        outside = self.enterContext(TemporaryDirectory())
        link.symlink_to(outside, target_is_directory=True)
        self.cli(dict(inserts=[dict(CUT, file="outside/x.mp4")]), *args, error="outside project")
        self.cli(dict(inserts=[CUT]), "--out", "outside/o", error="outside project")


if __name__ == "__main__":
    unittest.main()
