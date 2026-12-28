"""One real B008 frame sequence and interrupted Canvas batch regressions."""

import json
import os
import runpy
import unittest
from contextlib import chdir, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from canvas_render import Batch, _seal, fingerprint

HERE = Path(__file__).resolve().parent


class Checkpoints(unittest.TestCase):
    def setUp(self):
        d = self.enterContext(TemporaryDirectory(prefix="旧画 重用 "))
        self.enterContext(chdir(d))
        self.batch = Batch(
            ["K"],
            ["learn"],
            [3],
            lambda i: [],
            [0],
            None,
            lambda p, i: [0],
            lambda: "picture A",
        )
        self.raw = Path("learn_raw.mp4")
        self.receipt = self.raw.with_suffix(".picture.json")
        self.raw.write_bytes(b"fixture")
        self.packet = {
            "recipe": self.batch._recipe(0, "picture A"),
            "picture": fingerprint(self.raw),
            "events": [0],
        }
        self.packet["seal"] = _seal(self.packet)
        self.receipt.write_text(json.dumps(self.packet))

    def test_stale_even_with_same_length(self):
        self.assertEqual(self.batch.checkpoint(0, self.raw), [0])
        for name, changed in (
            ("fps", 24),
            ("source", lambda: "picture B"),
            ("frame_format", "png"),
            ("counts", [4]),
        ):
            with (
                patch.object(self.batch, name, changed),
                self.assertRaisesRegex(ValueError, "changed"),
            ):
                self.batch.checkpoint(0, self.raw)
        self.raw.write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "picture changed"):
            self.batch.checkpoint(0, self.raw)
        self.packet["events"] = [0.1]
        self.receipt.write_text(json.dumps(self.packet))
        with self.assertRaisesRegex(ValueError, "receipt"):
            self.batch.checkpoint(0, self.raw)

    def test_resume_requires_match_before_rechecking_existing_audit(self):
        self.enterContext(
            patch.object(self.batch, "scene", return_value=nullcontext("stage"))
        )
        movie = self.enterContext(patch.object(self.batch, "movie"))
        self.batch.source = lambda: "B"
        self.batch.resume(["K"])
        movie.assert_called_once()
        Path("out").mkdir()
        audit = Path("out/learn_audit.json")
        audit.write_text("{}")
        with self.assertRaisesRegex(ValueError, "unverified"):
            self.batch.resume(["K"])
        self.batch.source = lambda: "picture A"
        mix = Path("learn.wav")
        mix.write_bytes(b"first")
        inputs = dict(self.batch._inputs(0), audit=fingerprint(audit))
        Path("out/learn_inputs.json").write_text(json.dumps(inputs))
        with patch.object(self.batch, "recheck") as recheck:
            self.batch.resume(["K"])
            recheck.assert_called_once()
            mix.write_bytes(b"second")
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                self.batch.resume(["K"])
        movie.assert_called_once()

    def test_b009_validates_extents_before_saving(self):
        project = HERE.parent / "b-vibe/b009-minority-glass/render.py"
        validate = runpy.run_path(str(project))["batch"].validate_picture
        Path("proof").mkdir()
        page = Mock()
        page.evaluate.return_value = [28, 56, 457, 768]
        with self.assertRaisesRegex(ValueError, "unsafe composite"):
            validate(page, 0)
        proof = Path("proof/text_bounds.json")
        self.assertFalse(proof.exists())
        page.evaluate.return_value = [28, 56, 456, 768]
        validate(page, 0)
        self.assertEqual(json.loads(proof.read_text())["canvas"], [540, 960])

    @unittest.skipUnless(os.getenv("TEST_REAL_CANVAS"), "local Chromium and Playwright")
    def test_b008_renders_and_failed_validation_preserves_previous_picture(self):
        root = HERE.parent / "b-vibe/b008-learn"
        files = [
            HERE / "canvas_stage.js",
            *(root / s for s in ("score.js", "paint.js", "film.js")),
        ]
        self.batch.source = lambda: "\n".join(
            p.read_text(encoding="utf-8") for p in files
        )
        self.batch.events = lambda p, i: p.evaluate("stage.events.beats")
        self.batch.frame_format = "png"
        with self.batch.scene(2) as page:
            events = self.batch.picture(page, 0, self.raw)
            self.assertIn("expose", events)
            self.assertEqual(events, self.batch.checkpoint(0, self.raw))

            def reject(page, i):
                raise ValueError("failed full-frame bounds")

            with self.assertRaisesRegex(ValueError, "bounds"):
                self.batch.picture(page, 0, self.raw, validate=reject)
            self.assertEqual(events, self.batch.checkpoint(0, self.raw))


if __name__ == "__main__":
    unittest.main()
