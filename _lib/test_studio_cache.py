"""Studio decisions on a clean host. Standard library only, no renderer."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import studio
import media_tools


class StudioCacheTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.proj = root / "中文 试片"
        self.enterContext(patch.object(studio, "NODES", root / "missing"))
        studio.cmd_init(self.proj, "B", "demo", "试片")
        self.film = self.proj / "out/demo.mp4"
        self.sheet = self.proj / "check/final_sheet_demo.jpg"

    def test_clean_init_and_missing_dependencies(self):
        self.assertFalse((self.proj / "node_modules").is_symlink())
        step = self.status()["next"]
        self.assertEqual(step["stage"], "render")
        if "cmd" in step:
            self.assertIn(f'"{self.proj}"', step["cmd"])
        with self.assertRaisesRegex(FileNotFoundError, "npm ci"):
            studio.remotion_cli(self.proj)
        tool = self.proj / "node_modules/.bin" / ("remotion.cmd" if os.name == "nt" else "remotion")
        tool.parent.mkdir(parents=True)
        tool.touch()
        self.assertEqual(studio.remotion_cli(self.proj), tool)

    def test_research_check_no_private_library(self):
        import research_gate

        with patch.object(research_gate, "LIB", self.proj / "absent"):
            result = research_gate.check(self.proj)
        self.assertFalse(result["ok"])
        self.assertIn("cases.tsv", result["issues"][0])
        self.assertIn("episode_sha256", result["template"])
        (self.proj / "cases.tsv").write_text(
            "id\tline\taction\ttechnique\tframes\n"
            "block\tB\t格挡\t横移\t12-14\n"
            "voice\tA\t口播\t示范\t1-30\n",
            encoding="utf-8",
        )
        result = research_gate.check(self.proj)
        self.assertEqual([r["id"] for r in result["references"]], ["block"])
        self.assertFalse(result["approval"])

    def test_explicit_executable_paths(self):
        with patch.dict(os.environ, CHROME_PATH=sys.executable, FFMPEG="test path/ffmpeg"):
            self.assertEqual(studio.find_chrome(), Path(sys.executable).resolve())
            self.assertEqual(
                media_tools.playwright_options(None),
                {"executable_path": str(Path(sys.executable).resolve())},
            )
            self.assertEqual(media_tools.find_ffmpeg(), "test path/ffmpeg")
        with patch.dict(os.environ, CHROME_PATH=str(self.proj / "missing")):
            with self.assertRaisesRegex(FileNotFoundError, "CHROME_PATH"):
                studio.find_chrome()

    def status(self):
        cmd = [sys.executable, studio.__file__, self.proj, "next"]
        return json.loads(subprocess.check_output(cmd, env=dict(os.environ, PYTHONUTF8="1")))

    def seed(self):
        self.film.write_bytes(b"old video")
        self.sheet.write_bytes(b"old sheet")
        studio.save_stage(
            self.proj,
            "render",
            dict(
                status="done",
                frames_only=False,
                src_sha=studio._src_tree_sha(self.proj),
                mp4_sha=studio.sha256_file(self.film),
                sheet_sha=studio.sha256_file(self.sheet),
            ),
        )

    def test_cache_tracks_inputs_and_actual_files(self):
        self.seed()
        ep = studio.load_episode(self.proj)
        ep["publish"]["bilibili"]["title"] = "copy-only edit"
        studio.write_json(self.proj / "episode.json", ep)
        self.assertEqual(studio.cmd_render(self.proj)["status"], "cached")
        with patch.object(studio, "_require_render_host", side_effect=RuntimeError("need render")):
            for path in [
                self.sheet,
                self.film,
                self.proj / "public/assets/prop.png",
                self.proj / "src/index.ts",
            ]:
                with self.subTest(path=path):
                    self.seed()
                    path.write_bytes(b"new content")
                    with self.assertRaisesRegex(RuntimeError, "need render"):
                        studio.cmd_render(self.proj)
                    self.assertEqual(self.status()["next"]["stage"], "render")
            self.seed()
            ep["fps"] = 24
            studio.write_json(self.proj / "episode.json", ep)
            self.assertEqual(self.status()["stages"]["render"], "stale")

    def test_shared_inputs_survive_relocation_but_not_edits(self):
        for suffix in ("first", "copy"):
            directory = self.proj.parent / suffix
            (directory / "src").mkdir(parents=True)
            component = directory / "src/DirectorDsl.tsx"
            component.write_bytes(b"first version")
            with patch.object(studio, "HERE", directory):
                src = studio._src_tree_sha(self.proj)
                if suffix == "first":
                    expected = src
                else:
                    self.assertEqual(src, expected)
                component.write_bytes(b"second version")
                self.assertNotEqual(src, studio._src_tree_sha(self.proj))
                component.write_bytes(b"first version")
                (directory / "package-lock.json").write_text("{}")
                self.assertNotEqual(src, studio._src_tree_sha(self.proj))

    def render_fixture(self, *, dynamic=False, fail=None):
        if dynamic:
            ep = studio.load_episode(self.proj)
            ep.update(camera=True, width=1920, height=1080, line="A", audit_profile="a_line_16x9")
            studio.write_json(self.proj / "episode.json", ep)
            studio.write_json(self.proj / "src/timeline.json", {"durationSec": 1})
        self.seed()
        self.still = self.sheet.parent / "qa_00_f1.png"
        self.source = self.film.with_suffix(".source.mp4")
        self.edits = self.film.with_suffix(".edl.json")
        for path in (self.still, self.source, self.edits):
            path.write_bytes(b"old")
        files = [self.still, self.source, self.edits, self.film, self.sheet, self.proj / "state.json"]
        old = {path: path.read_bytes() for path in files}

        def encode(args, **kw):
            path = Path(args[4])
            self.assertNotIn(path, old)
            path.write_bytes(b"source")
            if fail == "encoder":
                raise RuntimeError("encoder")

        def camera(source, movie, *args):
            self.assertEqual(movie.parent, self.film.parent)
            self.assertNotEqual(movie, self.film)
            self.assertEqual(source.read_bytes(), b"source")
            movie.write_bytes(b"camera")
            movie.with_suffix(".edl.json").write_bytes(b"edits")
            if fail == "camera":
                raise RuntimeError("camera")

        def sheet(proj, episode, dest):
            self.assertEqual(Path(episode["output_mp4"]).read_bytes(), b"camera" if dynamic else b"source")
            self.assertNotEqual(dest, self.sheet)
            dest.write_bytes(b"new sheet")
            (dest.parent / self.still.name).write_bytes(b"new still")
            self.assertEqual({p: p.read_bytes() for p in old}, old)
            if fail == "QA":
                raise RuntimeError("QA")
            if fail == "inputs changed":
                (proj / "src/index.ts").write_bytes(b"new inputs")
            return [1]

        with (
            patch.object(studio, "_require_render_host"),
            patch.object(studio, "remotion_cli", return_value="remotion"),
            patch.object(studio, "browser_options", return_value=[]),
            patch.object(studio.subprocess, "run", encode),
            patch.object(studio, "_make_contact_sheet", sheet),
            patch.dict(sys.modules, camera_engine=SimpleNamespace(render=camera)),
        ):
            if fail:
                with self.assertRaisesRegex(RuntimeError, fail):
                    studio.cmd_render(self.proj, force=True)
                self.assertEqual({p: p.read_bytes() for p in old}, old)
            else:
                result = studio.cmd_render(self.proj, force=True)
                self.assertEqual(result["mp4"], str(self.film))
                self.assertEqual(result["sheet"], str(self.sheet))
                self.assertEqual(result["mp4_sha"], studio.sha256_file(self.film))
                self.assertEqual(self.sheet.read_bytes(), b"new sheet")
                self.assertEqual(self.still.read_bytes(), b"new still")
                self.assertEqual(studio.cmd_render(self.proj)["status"], "cached")
        self.assertEqual(set(self.film.parent.glob("*.mp4")), {self.film, self.source})
        self.assertEqual(list(self.film.parent.glob("*.edl.json")), [self.edits])

    def test_first_render_failure_never_advances_to_audit(self):
        def encode(args, **kw):
            Path(args[4]).write_bytes(b"partial")
            if failure == "encoder":
                raise RuntimeError("encoder")

        def extract(project, episode, dest):
            dest.write_bytes(b"incomplete")
            (dest.parent / "qa_00_f0.png").write_bytes(b"partial")
            raise RuntimeError("extraction")

        for failure in ("encoder", "extraction"):
            with (self.subTest(failure=failure), patch.object(studio, "_require_render_host"),
                  patch.object(studio, "remotion_cli", return_value="remotion"),
                  patch.object(studio, "browser_options", return_value=[]),
                  patch.object(studio.subprocess, "run", encode),
                  patch.object(studio, "_make_contact_sheet", extract),
                  self.assertRaisesRegex(RuntimeError, failure)):
                studio.cmd_render(self.proj)
            self.assertFalse(self.film.exists())
            self.assertFalse(self.sheet.exists())
            self.assertFalse(list(self.sheet.parent.glob("qa_*.png")))
            self.assertEqual(self.status()["next"]["stage"], "render")

        # A file already left behind by a previous version is not a receipt.
        self.film.write_bytes(b"orphan")
        self.assertEqual(self.status()["next"]["stage"], "render")
        with self.assertRaisesRegex(ValueError, "stale Studio render"):
            studio.cmd_audit(self.proj)
        studio.save_stage(self.proj, "render", {"status": "failed"})
        self.assertEqual(self.status()["next"]["stage"], "render")

    def test_failure_preserves_previous_render_and_all_qa_files(self):
        for error in ("encoder", "camera", "QA", "inputs changed"):
            with self.subTest(error=error):
                self.render_fixture(dynamic=True, fail=error)

    def test_staged_render_does_not_touch_unrelated_camera_outputs(self):
        self.render_fixture()
        self.assertEqual(self.film.read_bytes(), b"source")
        self.assertEqual(self.source.read_bytes(), b"old")
        self.assertEqual(self.edits.read_bytes(), b"old")

    def test_camera_cache_checks_both_source_and_edit_list(self):
        self.render_fixture(dynamic=True)
        self.assertEqual(self.film.read_bytes(), b"camera")
        self.assertEqual(self.source.read_bytes(), b"source")
        self.assertEqual(self.edits.read_bytes(), b"edits")
        for path in (self.source, self.edits):
            data = path.read_bytes()
            path.write_bytes(b"changed")
            self.assertEqual(self.status()["next"]["stage"], "render")
            path.write_bytes(data)

    def test_missing_check_frame_invalidates_cache(self):
        self.render_fixture()
        self.still.write_bytes(b"unrelated draft")
        self.assertEqual(self.status()["next"]["stage"], "render")

    def test_stills_cannot_approve_a_stale_movie(self):
        self.seed()
        (self.proj / "src/index.ts").write_text("changed")

        def stills(proj, episode, path):
            path.write_bytes(b"stills")
            return [0]

        with (
            patch.object(studio, "_require_render_host"),
            patch.object(studio, "remotion_cli"),
            patch.object(studio, "_make_contact_sheet", stills),
        ):
            self.assertIsNone(studio.cmd_render(self.proj, frames_only=True)["mp4"])
        self.assertEqual(self.sheet.read_bytes(), b"old sheet")
        self.assertEqual(self.status()["next"]["stage"], "render")
        with patch.object(studio, "_require_render_host", side_effect=RuntimeError("need render")):
            with self.assertRaisesRegex(RuntimeError, "need render"):
                studio.cmd_render(self.proj)


if __name__ == "__main__":
    unittest.main()
