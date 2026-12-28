"""Studio decisions on a clean host. Standard library only, no renderer."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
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
                    if path != self.sheet:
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
