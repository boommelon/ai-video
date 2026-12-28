"""Offline state-transition checks. Auditor and cover renderer write fixture bytes only."""
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import studio


class Delivery(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "双版 测试"
        self.ep = {"id": "demo", "design_mode": "blank", "audit_profile": "tier1_only",
                   "cover": {"theme": "dark", "assets": ["poster.png"]}}
        self.save()
        out = self.root / "out"
        out.mkdir()
        self.master = out / "demo.mp4"
        self.small = out / "demo_preview.mp4"
        self.state = self.root / "state.json"
        self.report = out / "audit_v3.json"
        self.asset = self.root / "poster.png"
        self.master.write_bytes(b"master")
        self.small.write_bytes(b"preview")
        self.asset.write_bytes(b"asset")
        self.good = dict(safety_passed=2, safety_total=2)
        self.response = dict(summary=self.good, preview=dict(summary=self.good))
        self.change = lambda: None
        self.run = self.enterContext(patch.object(studio.subprocess, "run", side_effect=self.audit_reply))
        self.enterContext(patch.object(studio, "_require_render_host"))
        self.render = self.enterContext(patch.object(studio, "_render_html_jpg", side_effect=self.cover_reply))

    def save(self):
        studio.write_json(self.root / "episode.json", self.ep)

    def audit_reply(self, args, **kwargs):
        self.change()
        dest = Path(args[args.index("--out")+1])
        studio.write_json(dest, self.response)
        return CompletedProcess(args, 0, "", "")

    def cover_reply(self, html, width, height, dest):
        dest.write_bytes(f"{width}x{height}\n{html}".encode())
        self.change()

    def next(self):
        return studio.cmd_status(self.root)["next"]["stage"]

    def test_inconsistent_pair_or_missing_counts(self):
        for summary in ({}, dict(safety_total=0, safety_passed=0), dict(safety_total=2, safety_passed=1)):
            self.response["preview"] = dict(summary=summary)
            with self.subTest(summary=summary), self.assertRaises(RuntimeError):
                studio.cmd_audit(self.root, strict=True)
            self.assertEqual(studio.load_state(self.root)["stages"]["audit"]["status"], "fail")
            self.assertEqual(self.next(), "audit")

    def test_inputs_changed_while_auditing(self):
        timeline = self.root / "src/timeline.json"
        studio.write_json(timeline, {"durationSec": 2})
        studio.cmd_audit(self.root)
        old = self.state.read_bytes(), self.report.read_bytes()
        for path in (self.master, self.small, timeline):
            before = path.read_bytes()
            self.change = lambda: path.write_bytes(b"other")
            with self.subTest(path=path), self.assertRaisesRegex(RuntimeError, "inputs changed"):
                studio.cmd_audit(self.root)
            self.assertEqual(old, (self.state.read_bytes(), self.report.read_bytes()))
            self.assertEqual(self.next(), "audit")
            path.write_bytes(before)

    def test_policy_and_report_are_part_of_audit(self):
        profile = self.root / "policy.json"
        studio.write_json(profile, {"version": 1})
        self.ep["audit_profile"] = str(profile)
        self.save()
        studio.cmd_audit(self.root)
        self.assertEqual(self.next(), "cover")
        studio.write_json(profile, {"version": 2})
        self.assertEqual(self.next(), "audit")
        self.ep["audit_profile"] = "tier1_only"
        self.save()
        studio.cmd_audit(self.root)
        self.ep["audit_profile"] = "a_line_16x9"
        self.save()
        self.assertEqual(self.next(), "audit")
        studio.cmd_audit(self.root)
        self.report.write_bytes(b"different")
        self.assertEqual(self.next(), "audit")

    def test_attachments_follow_current_mix(self):
        studio.write_json(self.root / "src/timeline.json", {})
        voice = self.root / "audio/voice_metrics.json"
        stamps = voice.with_name("char_stamps.json")
        studio.write_json(voice, {"rate": 3})
        studio.write_json(stamps, [{"c": "旧"}])
        studio.cmd_audit(self.root)
        self.assertIn("--voice", self.run.call_args.args[0])
        self.assertEqual(studio._voice_attachment(self.root, stamps.name), stamps)
        studio.save_stage(self.root, "audio", {"status": "detached"})
        self.assertIsNone(studio._voice_attachment(self.root, stamps.name))
        self.assertEqual(self.next(), "audit")
        studio.cmd_audit(self.root)
        args = self.run.call_args.args[0]
        self.assertNotIn("--voice", args)
        self.assertNotEqual(args[args.index("--stamps")+1], str(stamps))
        studio.save_stage(self.root, "audio", {"status": "done", "files": {voice.name: studio.sha256_file(voice)}})
        self.assertEqual(studio._voice_attachment(self.root, voice.name), voice)
        self.assertIsNone(studio._voice_attachment(self.root, stamps.name))

    def test_cover_cache_tracks_sources_outputs_and_platforms(self):
        studio.cmd_audit(self.root)
        result = studio.cmd_cover(self.root)
        self.assertEqual(studio.cmd_cover(self.root)["status"], "cached")
        self.assertEqual(self.next(), "publish_draft")
        for path in (self.asset, Path(result["files"]["bilibili"])):
            path.write_bytes(b"changed")
            self.assertEqual(self.next(), "cover")
            self.assertEqual(studio.cmd_cover(self.root)["status"], "done")
        self.ep["cover"]["theme"] = "whiteboard"
        self.save()
        self.assertEqual(self.next(), "cover")
        self.ep["cover"]["platforms"] = ["unsupported"]
        self.save()
        with self.assertRaises(ValueError):
            studio.cmd_cover(self.root)

    def test_render_failure_or_source_edit_preserves_set(self):
        result = studio.cmd_cover(self.root)
        files = [self.state, *(Path(v) for v in result["files"].values())]
        old = {p: p.read_bytes() for p in files}

        def fail_second():
            if self.render.call_count % 2 == 0:
                raise OSError("second cover failed")

        self.change = fail_second
        with self.assertRaises(OSError):
            studio.cmd_cover(self.root, force=True)
        self.assertEqual(old, {p: p.read_bytes() for p in files})
        self.change = lambda: self.asset.write_bytes(b"edited")
        with self.assertRaisesRegex(RuntimeError, "inputs changed"):
            studio.cmd_cover(self.root, force=True)
        self.assertEqual(old, {p: p.read_bytes() for p in files})

    def test_receipt_write_failure_keeps_report(self):
        studio.cmd_audit(self.root)
        old = self.state.read_bytes(), self.report.read_bytes()
        self.response["summary"] = dict(safety_passed=0, safety_total=1)
        with patch.object(studio, "save_stage", side_effect=OSError("receipt")), self.assertRaises(OSError):
            studio.cmd_audit(self.root)
        self.assertEqual(old, (self.state.read_bytes(), self.report.read_bytes()))

    def publisher(self):
        try:
            import publish_waymark as publisher
        except ModuleNotFoundError as exc:
            if exc.name != "PIL":
                raise
            self.skipTest("publisher requires Pillow")
        image = self.enterContext(patch.object(publisher.Image, "open"))
        image.return_value.__enter__.return_value.size = (1920, 1080)
        self.ep["publish"] = {"bilibili": {"title": "离线预检"}}
        self.save()
        return publisher

    def test_preflight_blocks_stale_production_before_review(self):
        self.ep["production"] = {"picture": "public/plate.mp4"}
        publisher = self.publisher()
        picture = self.enterContext(patch("production.picture_issue", return_value=None))
        sheet = self.root / "check/final_sheet_demo.jpg"
        sheet.parent.mkdir()
        sheet.write_bytes(b"qa")
        studio.save_stage(self.root, "render", dict(status="done", src_sha=studio._src_tree_sha(self.root),
                         mp4_sha=studio.sha256_file(self.master), sheet_sha=studio.sha256_file(sheet)))
        check = lambda: publisher.preflight_check(self.root, "bilibili")
        self.assertFalse(check()["ok"])
        pending = self.small.rename(self.root / "pending.mp4")
        studio.cmd_audit(self.root)
        self.assertFalse(check()["ok"])
        studio.cmd_cover(self.root)
        self.assertIn("master and preview audit", str(check()["blocking_checks"]))
        pending.rename(self.small)
        studio.cmd_audit(self.root)
        ready = check()
        self.assertTrue(ready["ok"], ready["errors"])
        picture.return_value = "stale picture"
        self.assertIn("stale picture", str(check()["blocking_checks"]))
        with self.assertRaises(ValueError):
            publisher.record_review(self.root, "bilibili", ready["snapshot"], "a", "b", "fixture")
        picture.return_value = None
        studio.write_json(self.root / "src/new.json", {"edit": 1})
        self.assertIn("production render", str(check()["blocking_checks"]))

    def test_preflight_follows_receipts_without_production_or_glob_fallback(self):
        publisher = self.publisher()
        studio.cmd_audit(self.root)
        files = studio.cmd_cover(self.root)["files"]
        check = lambda platform="bilibili": publisher.preflight_check(self.root, platform)
        self.assertTrue(check()["ok"])
        self.assertEqual(check("zhihu")["cover"], files["bilibili"])
        self.assertEqual(check("xhs")["cover"], files["xhs"])
        self.report.write_bytes(b"new")
        self.assertFalse(check()["ok"])
        studio.cmd_audit(self.root)
        self.asset.write_bytes(b"new")
        self.assertFalse(check()["ok"])
        studio.cmd_cover(self.root)
        Path(files["xhs"]).write_bytes(b"changed")
        self.assertFalse(check("xhs")["ok"])
        self.ep["cover"]["platforms"] = ["bilibili"]
        self.save()
        studio.cmd_cover(self.root)
        self.assertTrue(check()["ok"])
        self.assertFalse(check("xhs")["ok"])
        self.assertIsNone(check("xhs")["cover"])


if __name__ == "__main__":
    unittest.main()
