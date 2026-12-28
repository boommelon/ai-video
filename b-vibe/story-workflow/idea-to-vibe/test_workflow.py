import json,os,shutil,subprocess,sys
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import workflow as w
base=Path(__file__).resolve().parent
def runcli(r,*args,ok=True):
    result=subprocess.run([sys.executable,str(base/"workflow.py"),str(r),*args],capture_output=True,text=True,encoding="utf-8",timeout=1800 if args[0] == "render" else 60)
    assert (result.returncode==0) is ok,(args,result.returncode,result.stderr)
    return json.loads(result.stdout) if ok else result.stderr


class ProgressTests(unittest.TestCase):
    def test_render_budget_renews_only_when_output_grows(self):
        # Drive a real subprocess and allow plenty of headroom at startup.
        binary = Path(sys.executable)
        with TemporaryDirectory() as tmp, patch.object(w, "remotion_tool", return_value=binary):
            cmd = [binary, "-u", "-c", "import time; print('start'); time.sleep(0.7); print('done')"]
            self.assertIn("done", w.command(cmd, tmp, timeout=0.5))
            with self.assertRaisesRegex(ValueError, "没有进展"):
                w.command([binary, "-c", "import time; time.sleep(10)"], tmp, timeout=0.2)


class ResumeTests(unittest.TestCase):
    """Exercise real files, CLI status and review. Stub the media subprocesses only."""

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        run = self.run_dir = Path(temp.name)/"中文 trial"
        w.brief_init(run, "TEST", "curiosity")
        w.propose(run, w.read(base/"fixtures/choices.json"))
        w.choose(run, "paper-bird-plan", "owner")  # Temporary synthetic owner, never a real project
        doc = w.read(base.parent/"cases/paper-bird-plan.json")
        (run/"src").mkdir()
        for beat, name in zip(doc["beats"], ("opening", "pressure", "release")):
            beat["shot_id"] = name
            shutil.copyfile(base/"fixtures"/f"{name}.tsx", run/"src"/f"{name}.tsx")
        w.plan(run, doc)
        nodes, media = run/"node_modules", run/"bin"
        (nodes/".bin").mkdir(parents=True)
        media.mkdir()
        self.enterContext(patch.multiple(w, NODES=nodes, command=self.command))
        self.enterContext(patch.dict(os.environ, FFMPEG=str(media/"ffmpeg"), FFPROBE=str(media/"ffprobe")))
        for tool in (w.remotion_tool(), media/"ffmpeg", media/"ffprobe"):
            tool.touch()
            tool.chmod(0o700)
        self.calls = []
        self.interrupt = None

    def command(self, args, cwd):
        if args[0].name == "ffprobe":
            # Bytes stand in for video, even when different revisions render identically.
            frames = {"opening":60, "pressure":90, "release":90, "draft":240}
            return json.dumps({"streams":[{"codec_type":"video", "codec_name":"h264", "width":540,
                "height":960, "r_frame_rate":"30/1", "time_base":"1/90000"}],
                "frames":[{"best_effort_timestamp":i*3000} for i in range(frames[args[-1].read_text()])]})
        if args[0] == w.remotion_tool():
            name, out = args[2].stem, args[4]
        else:
            name, out = "draft", args[-1]
            manifest = args[args.index("-i")+1].read_text(encoding="utf-8")
            self.assertIn("中文 trial", manifest)
            self.assertLess(manifest.index("opening"), manifest.index("pressure"))
            self.assertLess(manifest.index("pressure"), manifest.index("release"))
        self.calls.append(name)
        out.write_text(name)
        if name == self.interrupt:
            raise ValueError("interrupted")

    def test_same_length_preview_with_one_irregular_timestamp(self):
        def altered(args, cwd):
            result = json.loads(self.command(args, cwd))
            result["frames"][24]["best_effort_timestamp"] += 1500
            return json.dumps(result)
        fixture = self.run_dir/"clock.mp4"
        fixture.write_text("opening")
        with patch.object(w, "command", altered), self.assertRaisesRegex(ValueError, "F24"):
            w.probe(self.run_dir, fixture)

    def test_missing_tool_and_explicit_paths(self):
        self.assertTrue(w.probe_tools())
        self.assertEqual(w.media_tool("ffprobe"), (self.run_dir/"bin/ffprobe").resolve())
        missing = self.run_dir/"bin/no-ffprobe"
        with patch.dict(os.environ, FFPROBE=str(missing)):
            self.assertEqual(w.next_step(self.run_dir)["missing_tools"], [str(missing.resolve())])
            with self.assertRaisesRegex(ValueError, "no-ffprobe"):
                w.render(self.run_dir, None)
        self.assertEqual(self.calls, [])

    def test_umbrella_example_from_another_directory(self):
        sample = self.run_dir/"示例 run"
        args = [sys.executable, "-X", "utf8", base/"umbrella-transfer/prepare.py", sample]
        result = subprocess.run(args, cwd=self.run_dir, capture_output=True, check=True)
        status = json.loads(result.stdout)
        self.assertEqual(status["render_shots"], ["peek", "notice", "share"])
        self.assertFalse(status["missing_sources"])
        self.assertEqual(w.read(sample/"selected.json")["by"], "engineering-fixture")
        self.assertNotEqual(subprocess.run(args, cwd=self.run_dir, capture_output=True).returncode, 0)

    def test_preflight_and_resume(self):
        run = self.run_dir
        (run/"src/release.tsx").write_bytes(b"")
        self.assertEqual(runcli(run, "next")["missing_sources"], ["release"])
        with self.assertRaisesRegex(ValueError, "release"):
            w.render(run, None)
        self.assertEqual(self.calls, [])
        shutil.copyfile(base/"fixtures/release.tsx", run/"src/release.tsx")

        self.interrupt = "pressure"
        with self.assertRaisesRegex(ValueError, "interrupted"):
            w.render(run, None)
        self.assertEqual(runcli(run, "next")["reuse_shots"], ["opening"])
        self.assertFalse((run/"preview.json").exists())
        self.interrupt = "draft"
        with self.assertRaisesRegex(ValueError, "interrupted"):
            w.render(run, None)
        self.assertEqual(self.calls, ["opening", "pressure", "pressure", "release", "draft"])
        self.assertEqual(runcli(run, "next")["render_shots"], [])
        self.interrupt = None
        w.remotion_tool().unlink()
        self.assertEqual(w.render(run, None)["rendered"], [])
        self.assertEqual(runcli(run, "next")["stage"], "REVIEW")

    def test_stale_preview_and_review(self):
        run = self.run_dir
        old = w.render(run, None)
        result = runcli(run, "review", "pass", "--reviewer", "owner", "--sha", old["sha256"],
                        "--manifest", old["manifest_sha256"], "--note", "TEST only, synthetic owner")
        self.assertEqual(result["stage"], "READY_FOR_ART_AND_FULL_PLAN")
        for path, todo in ((old["file"], []), (old["shots"]["release"]["file"], ["release"]),
                           ("src/release.tsx", ["release"])):
            with self.subTest(path=path):
                target = run/path
                original = target.read_bytes()
                target.write_bytes(b"changed")
                self.assertEqual(runcli(run, "next")["render_shots"], todo)
                with self.assertRaisesRegex(ValueError, "当前播放文件"):
                    w.review(run, "pass", "owner", old["sha256"], "TEST", manifest=old["manifest_sha256"])
                target.write_bytes(original)
        # A change during assembly cannot publish a preview of the wrong input.
        entry = run/"src/opening.tsx"
        original = entry.read_bytes()
        def edit_during_assembly(args, cwd):
            result = self.command(args, cwd)
            if args[0].name == "ffmpeg":
                entry.write_bytes(b"changed during assembly")
            return result
        with patch.object(w, "command", edit_during_assembly), self.assertRaisesRegex(ValueError, "合片中"):
            w.render(run, None)
        self.assertEqual(w.read(run/"preview.json"), old)
        self.assertEqual(w.next_step(run)["render_shots"], ["opening"])
        entry.write_bytes(original)

        w.revise(run, "pressure", w.read(base/"fixtures/repair.json"), "TEST")
        with self.assertRaisesRegex(ValueError, "pressure"):
            w.render(run, "opening")
        self.interrupt = "draft"
        with self.assertRaisesRegex(ValueError, "interrupted"):
            w.render(run, "pressure")
        self.assertEqual(w.read(run/"preview.json"), old)
        self.interrupt = None
        new = w.render(run, None)
        self.assertEqual(new["sha256"], old["sha256"])
        self.assertEqual(new["changed"], ["pressure"])
        self.assertEqual(new["rendered"], [])
        self.assertEqual(runcli(run, "next")["stage"], "REVIEW")

    def test_late_review_cannot_approve_identical_bytes_from_another_revision(self):
        import studio

        run = self.run_dir
        one = w.render(run, None)
        sent = runcli(run, "next")
        self.assertEqual(sent["manifest_sha256"], one["manifest_sha256"])
        args = ["--reviewer", "owner", "--sha", sent["sha256"], "--note", "synthetic test"]
        self.assertIn("--manifest", runcli(run, "review", "pass", *args, ok=False))
        w.revise(run, "pressure", w.read(base/"fixtures/repair.json"), "TEST")
        two = w.render(run, "pressure")
        self.assertEqual(one["sha256"], two["sha256"])
        self.assertNotEqual(one["manifest_sha256"], two["manifest_sha256"])
        for decision in ("pass", "revise"):
            message = runcli(run, "review", decision, *args, "--manifest", sent["manifest_sha256"],
                             "--shot", "pressure", ok=False)
            self.assertIn("当前播放文件", message)
        self.assertFalse((run/"review.json").exists())

        # Old CLI could stamp today's matching manifest onto yesterday's answer.
        w.save(run/"review.json", dict(preview_sha256=two["sha256"], manifest_sha256=two["manifest_sha256"],
                                       decision="pass", reviewer="owner", note="legacy synthetic approval"))
        self.assertEqual(runcli(run, "next")["stage"], "REVIEW")
        with self.assertRaisesRegex(ValueError, "Promote blocked"):
            studio.cmd_promote(run.parent/"episode", run)
        result = runcli(run, "review", "pass", *args, "--manifest", two["manifest_sha256"])
        self.assertEqual(result["stage"], "READY_FOR_ART_AND_FULL_PLAN")
        current = (run/"review.json").read_bytes()
        self.assertIn("当前播放文件", runcli(run, "review", "revise", *args, "--shot", "pressure",
                                         "--manifest", one["manifest_sha256"], ok=False))
        self.assertEqual((run/"review.json").read_bytes(), current)

        # Even without a revision bump, a different source invalidates a pending review.
        (run/"src/pressure.tsx").write_bytes(b"another implementation")
        three = w.render(run, "pressure")
        self.assertEqual(two["revision"], three["revision"])
        self.assertEqual(two["sha256"], three["sha256"])
        self.assertNotEqual(two["manifest_sha256"], three["manifest_sha256"])
        self.assertIn("当前播放文件", runcli(run, "review", "pass", *args,
                                         "--manifest", two["manifest_sha256"], ok=False))
        self.assertEqual(runcli(run, "next")["stage"], "REVIEW")

    def test_handoff_preserves_the_reviewed_cut_and_isolates_rework(self):
        import production
        import studio

        run = self.run_dir
        proj = run.parent / "正式 工程"
        raw = w.render(run, None)
        self.assertIn("本人", runcli(run, "handoff", str(proj), ok=False))
        w.review(run, "pass", "owner", raw["sha256"], "synthetic approval for temporary test",
                 manifest=raw["manifest_sha256"])
        studio.cmd_promote(proj, run)
        episode = (proj/"episode.json").read_bytes()
        edits = run.parent / "改剪.json"
        w.save(edits, {"opening":{"out":58}, "pressure":{"in":5,"out":87,"events":{"press":8}},
                       "release":{"remake":"放手前短暂停顿", "events":{"lift":2}}})
        with patch.object(production, "count_frames", side_effect=[60,90]):
            result = w.handoff(run, proj, edit=edits)
        root = Path(result["workspace"])
        self.assertEqual(result["shots"], {"opening":"reuse", "pressure":"reuse", "release":"ready"})
        self.assertEqual(result["frames"], 230)
        self.assertEqual(result["events"], {"press":61/30, "lift":142/30})
        self.assertEqual((proj/"episode.json").read_bytes(), episode)
        self.assertFalse((proj/".production/jobs.sqlite3").exists())
        self.assertFalse((root/"takes/release.mp4").exists())
        self.assertFalse((root/"review.json").exists())
        self.assertTrue(result["needs_visual_review"])
        first, pressure, last = production.plan(root)["shots"]
        self.assertEqual(pressure["media"]["start"], 5)
        self.assertEqual(pressure["media"]["stop_exclusive"], 87)
        self.assertIn("白折线", pressure["request"]["prompt"])
        self.assertIn("放手前短暂停顿", last["request"]["prompt"])
        self.assertEqual(last["request"]["shot"]["local_events"], [{"frame":2, "name":"lift"}])
        with self.assertRaisesRegex(ValueError, "同名"):
            w.handoff(run, proj)
        (root/"src/pressure.tsx").write_bytes(b"revised")
        self.assertEqual([s["status"] for s in production.plan(root)["shots"]], ["reuse","ready","ready"])

    def test_handoff_refuses_stale_approvals_and_partial_imports(self):
        import production
        import studio

        run, proj = self.run_dir, self.run_dir.parent / "production"
        raw = w.render(run, None)
        w.review(run, "pass", "owner", raw["sha256"], "synthetic approval for temporary test",
                 manifest=raw["manifest_sha256"])
        studio.cmd_promote(proj, run)
        edits = run.parent / "edit.json"
        for item in [{"ghost":{}}, {"opening":{"out":61}}, {"pressure":{"in":True}},
                     {"opening":{"out":59, "events":{"click":59}}},
                     {"opening":{"events":{"click":0}}, "pressure":{"events":{"click":0}}}]:
            w.save(edits, item)
            with self.assertRaises(ValueError):
                w.handoff(run, proj, edit=edits)
        with patch.object(production, "count_frames", side_effect=[60, 91]):
            with self.assertRaisesRegex(ValueError, "实际帧数"):
                w.handoff(run, proj)
        self.assertFalse(list((proj/".production").iterdir()))
        (proj/"src/roughcut_shots/opening.tsx").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "批准版本"):
            w.handoff(run, proj)
        (run/"src/opening.tsx").write_bytes(b"changed")
        self.assertIn("本人", runcli(run, "handoff", str(proj), ok=False))
        self.assertFalse((proj/".production/animatic").exists())

    def test_legacy_cache_requires_reassembly_and_fresh_review(self):
        run = self.run_dir
        rec = w.render(run, None)
        for name in rec["shots"]:
            (run/"shots"/f"{name}.json").unlink()
        rec.pop("inputs_sha256")
        w.save(run/"preview.json", rec)
        w.save(run/"review.json", {"decision":"pass", "preview_sha256":rec["sha256"], "reviewer":"owner"})
        self.assertEqual(w.next_step(run)["render_shots"], [])
        self.assertEqual(w.render(run, None)["rendered"], [])
        self.assertEqual(runcli(run, "next")["stage"], "REVIEW")


def main():
    import argparse
    p = argparse.ArgumentParser()
    directory = p.add_mutually_exclusive_group()
    directory.add_argument("--keep", type=Path)
    directory.add_argument("--resume-fixture", type=Path, help="continue the initial render of a kept paper-bird test")
    p.add_argument("--full", action="store_true")
    a = p.parse_args()
    if a.resume_fixture and (not a.full or not __debug__):
        p.error("--resume-fixture requires --full and assertions enabled")
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    if not unittest.TextTestRunner().run(suite).wasSuccessful():
        raise SystemExit(1)
    if a.resume_fixture:
        return exercise_render(a.resume_fixture.resolve(), base/"fixtures")
    with TemporaryDirectory() as tmp:
        run=a.keep.resolve() if a.keep else Path(tmp)/"trial"
        fix=base/"fixtures"
        deck=json.loads((fix/"choices.json").read_text())
        for i in range(3):
            assert deck["cards"][i]["kind"]=="fiction"
        assert runcli(run,"init","--text","做一条有趣的情感短片，有一个能用画面看出来的反转")["stage"]=="RESEARCH_AND_PROPOSE"
        bad=Path(tmp)/"bad.json"
        dup=json.loads(json.dumps(deck));dup["cards"][1]["mechanism"]=dup["cards"][0]["mechanism"]
        w.save(bad,dup)
        assert "不同表达机制" in runcli(run,"propose",str(bad),ok=False)
        factual=json.loads(json.dumps(deck));factual["cards"][0]["kind"]="factual"
        w.save(bad,factual)
        assert "事实题" in runcli(run,"propose",str(bad),ok=False)
        assert runcli(run,"propose",str(fix/"choices.json"))["stage"]=="OWNER_PICK"
        assert runcli(run,"choose","paper-bird-plan","--by","engineering-fixture")["stage"]=="PLAN"
        assert "不能覆盖" in runcli(run,"propose",str(fix/"choices.json"),ok=False)
        doc=json.loads((base.parent/"cases/paper-bird-plan.json").read_text())
        for b,ident in zip(doc["beats"],["opening","pressure","release"]):b["shot_id"]=ident
        source=Path(tmp)/"plan.json";w.save(source,doc)
        assert runcli(run,"plan",str(source))["stage"]=="RENDER_HOOK"
        if not a.full:
            assert runcli(run,"next")["stage"]=="RENDER_HOOK"
            print("Contract tests passed.")
            return
        (run/"src").mkdir()
        for name in ["opening","pressure","release"]:shutil.copyfile(fix/(name+".tsx"),run/"src"/(name+".tsx"))
        exercise_render(run, fix)


def exercise_render(run, fix):
    selected = w.read(run/"selected.json")
    assert selected["by"] == "engineering-fixture" and selected["card"]["id"] == "paper-bird-plan"
    assert not (run/"preview.json").exists() and not (run/"review.json").exists()
    for name in ("opening.tsx", "pressure.tsx", "release.tsx"):
        assert (run/"src"/name).read_bytes() == (fix/name).read_bytes()
    pending = runcli(run,"next")["render_shots"]
    first=runcli(run,"render")
    assert first["rendered"] == pending
    assert first["frames"]==240 and first["changed"]==["opening","pressure","release"]
    assert runcli(run,"next")["stage"]=="REVIEW"
    sent = ("--reviewer", "engineering-fixture", "--sha", first["sha256"], "--manifest", first["manifest_sha256"])
    assert "工程夹具" in runcli(run, "review", "pass", *sent, "--note", "TEST - not actual approval", ok=False)
    f = runcli(run, "review", "revise", *sent, "--note", "工程回归：压痕对比不明，只动压力镜", "--shot", "pressure")
    assert f["stage"]=="REPAIR_SHOT"
    assert runcli(run,"revise","pressure",str(fix/"repair.json"),"--reason","工程回归：让接触点更清晰")["revision"]==2
    assert runcli(run,"next")["stage"]=="RENDER_REVISED_SHOT"
    shutil.copyfile(fix/"pressure-v2.tsx",run/"src"/"pressure.tsx")
    second=runcli(run,"render","--shot","pressure")
    assert second["frames"]==240 and second["changed"]==["pressure"]
    assert first["shots"]["opening"]==second["shots"]["opening"]
    assert first["shots"]["release"]==second["shots"]["release"]
    assert first["sha256"]!=second["sha256"]
    assert "当前播放文件" in runcli(run, "review", "revise", *sent, "--note", "stale", "--shot", "pressure", ok=False)
    assert runcli(run,"next")["stage"]=="REVIEW"
    print(json.dumps({"engineering_fixture":True,"first_rendered":pending,"preview_seconds":8,"frames":240,"first":first["file"],"revised":second["file"],"rerendered":second["changed"],"unchanged_verified":["opening","release"],"old_review_invalidated":True,"visual_authorization":"none"},ensure_ascii=False,indent=2))


if __name__=="__main__":main()
