"""Regression tests for opt-in creative choices. No rendering, network or inference."""
import contextlib
import io
import shlex
import wave
from itertools import product
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio
import visual_ecg as ecg


class CreativeDefaultsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_default_does_not_route_any_topic(self):
        titles = ["汽水瓶里的夏天", "两个摆钟为什么会同步", "猫和电梯", "榫卯怎么卡紧", "纸鸟飞过雨夜", "孤独与告别"]
        with patch.object(studio.SP, "recommend_styles", side_effect=AssertionError("style router")), \
             patch.object(studio.NT, "recommend_template", side_effect=AssertionError("narrative router")), \
             patch.object(studio.DG, "recommend_b_archetype", side_effect=AssertionError("B-line router")):
            for line, design in product("AB", ("blank", "adaptive")):
                for idx, title in enumerate(titles):
                    with self.subTest(line=line, title=title, design=design):
                        proj = self.root / f"{line}{design}{idx}"
                        kwargs = {} if design == "blank" else {"design": design}
                        res = studio.cmd_init(proj, line, proj.name, title, **kwargs)
                        ep = studio.load_episode(proj)
                        self.assertEqual(res["design_mode"], design)
                        self.assertEqual(res["style_candidates"] + res["narrative_candidates"], [])
                        self.assertFalse({"style", "narrative"} & ep.keys())
                        self.assertEqual("design_system" in ep, design == "adaptive")
                        ds = ep.get("design_system", {})
                        self.assertFalse({"vibe_archetype", "vibe_paradigm"} & ds.keys())
                        self.assertFalse(ds.get("invariants", {}).keys() - {"vertical_safe_zone"})
                        self.assertFalse(studio.camera_enabled(ep))
                        self.assertEqual(ep["audit_profile"], "tier1_only" if line == "A" else "b_line_9x16")
                        self.assertFalse({"bgm_style", "bpm", "sfx_paradigm"} & ep["audio"].keys())
                        self.assertFalse({"theme", "badge", "accent"} & ep["cover"].keys())
                        self.assertFalse(ep["tts"]["enabled"])
                        self.assertFalse({"instruct", "prompt_wav"} & ep["tts"].keys())
                        self.assertEqual((ep["width"], ep["height"]), (1920, 1080) if line == "A" else (1080, 1920))
                        report = studio.cmd_story_check(proj)
                        self.assertTrue(report["ok"], report)
                        self.assertEqual(report["design_mode"], design)
                        self.assertFalse(report["warnings"], report)
                        brief = studio.cmd_design(proj, brief=True)["brief"]
                        self.assertNotIn("preset", brief)
                        self.assertNotIn("美学死底线", brief)
                        if line == "B":
                            self.assertIn("右侧 15% 与底部 20%", brief)

    def test_init_cli_and_hygiene_failure_before_writing(self):
        proj = self.root / "sample"
        argv = ["studio.py", str(proj), "init", "--line", "B", "--id", "sample", "--title", "三只猫"]
        with patch.object(studio, "AI_VIDEO_ROOT", self.root), patch.object(sys, "argv", argv):
            (self.root / "GEMINI.md").write_text("wrong", encoding="utf-8")
            with self.assertRaises(SystemExit) as err, contextlib.redirect_stderr(io.StringIO()) as msg:
                studio.main()
            self.assertEqual(err.exception.code, 2)
            self.assertIn("AGENTS.md", msg.getvalue())
            self.assertFalse(proj.exists())
            with patch("repo_hygiene.check_repo_hygiene", return_value={"ok": True}) as check, \
                 contextlib.redirect_stdout(io.StringIO()) as out:
                studio.main()
            check.assert_called_once()
            self.assertEqual(json.loads(out.getvalue())["design_mode"], "blank")

    def test_explicit_choices_are_independent(self):
        a = self.root / "script"
        b = self.root / "style"
        with patch.object(studio.SP, "recommend_styles", side_effect=AssertionError), \
             patch.object(studio.NT, "recommend_template", side_effect=AssertionError):
            studio.cmd_init(a, "A", a.name, "独白", narrative="vox_evidence")
            studio.cmd_init(b, "A", b.name, "例子", style="daylight_bento")
        self.assertNotIn("style", studio.load_episode(a))
        self.assertEqual(studio.load_episode(a)["narrative"]["template"], "vox_evidence")
        self.assertNotIn("narrative", studio.load_episode(b))
        self.assertEqual(studio.load_episode(b)["style"]["preset"], "daylight_bento")

    def test_explicit_legacy_preset_both_lines(self):
        for line in "AB":
            proj = self.root / (line + "preset")
            res = studio.cmd_init(proj, line, proj.name, "故事", design="preset", history_path=self.root / "previous.json")
            ep = studio.load_episode(proj)
            self.assertTrue(res["style_candidates"])
            self.assertEqual(ep["audio"]["bgm_style"], ep["style"]["bgm_style"])
            self.assertEqual(ep["cover"]["theme"], ep["style"]["cover_theme"])
            self.assertEqual("narrative" in ep, line == "A")
            self.assertNotIn("design_system", ep)
            if line == "A":
                self.assertEqual(ep["audit_profile"], "a_line_16x9")

    def test_blank_no_automatic_audio_or_cover(self):
        with patch.object(studio, "_render_html_jpg", side_effect=AssertionError), \
             patch.object(studio, "_synth_apple_tech_bgm", side_effect=AssertionError):
            for design in ("blank", "adaptive"):
                proj = self.root / design
                studio.cmd_init(proj, "A", "sample", "独白", design=design)
                self.assertEqual(studio.cmd_cover(proj)["status"], "skipped")
                self.assertEqual(studio.cmd_audio(proj)["status"], "skipped")

    def test_tts_uses_limited_sftp_batches(self):
        proj = self.root / "带 空格"
        studio.cmd_init(proj, "A", "test", "本机配音")
        ep = studio.load_episode(proj)
        ep["tts"].update(enabled=True, chunks=[{"id": k, "text": "你好"} for k in ("a", "b")])
        studio.write_json(proj / "episode.json", ep)
        receipt = {"files": []}

        def fake_run(args, **kwargs):
            if args[0] != "sftp":
                return
            lines = [shlex.split(s) for s in kwargs["input"].decode().splitlines()]
            if lines[0][0] == "put":
                receipt["job_sha"] = studio.sha256_file(Path(lines[1][1]))
                return
            path = Path(lines[1][2])
            with wave.open(str(path), "wb") as wav:
                wav.setparams((1, 2, 24000, 0, "NONE", ""))
                wav.writeframes(bytes([1, 0]) * 8)
            receipt["files"].append(dict(slot=0, frames=8, rate=24000, sha=studio.sha256_file(path)))
            studio.write_json(Path(lines[0][2]), receipt)

        with patch.object(studio.subprocess, "run", side_effect=fake_run) as run:
            result = studio.cmd_tts(proj)
        self.assertEqual(result["synthesized"], ["a"])
        self.assertEqual(result["reused"], ["b"])
        upload, remote, download = run.call_args_list
        self.assertEqual(remote.args[0][:2], ["ssh", "render-host"])
        for call in (upload, download):
            self.assertEqual(call.args[0], ["sftp", "-R", "2", "-B", "16384", "-b", "-", "render-host"])
            self.assertEqual(len(call.kwargs["input"].splitlines()), 2)
        batch = result["batch"]
        self.assertIn(f'"/E:/tools/tts/CosyVoice/{batch}.json"', upload.kwargs["input"].decode())
        self.assertIn(f'get "/E:/tools/tts/CosyVoice/{batch}/0.wav" "', download.kwargs["input"].decode())

    def test_ecg_strict_without_explicit_minimum_is_advisory(self):
        argv = ["visual_ecg.py", "hold.mp4", "--out-dir", str(self.root), "--strict"]
        with patch.object(ecg, "extract_visual_ecg", return_value={"visual_ecg_score": 1, "is_advisory": True}), \
             patch.object(ecg, "render_ecg_monitor_png", return_value="unused"), \
             patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            ecg.main()
            report = self.root / "ecg_hold.json"
            self.assertTrue(json.loads(report.read_text())["is_advisory"])
            argv.extend(["--min-score", "50"])
            with self.assertRaises(SystemExit) as err:
                ecg.main()
            self.assertEqual(err.exception.code, 2)
            self.assertFalse(json.loads(report.read_text())["is_advisory"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
