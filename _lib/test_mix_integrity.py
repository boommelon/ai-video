"""Studio mix, editable shot clock and release receipts. No model or account."""
from pathlib import Path
from tempfile import TemporaryDirectory
import random
import unittest
import wave
from unittest.mock import patch

import studio


class MixIntegrity(unittest.TestCase):
    def setUp(self):
        self.project = Path(self.enterContext(TemporaryDirectory())) / "双镜 台词"
        p = self.project
        (p/"audio").mkdir(parents=True)
        self.source = p/"audio/room.wav"
        with wave.open(str(self.source), "wb") as w:
            w.setparams((1, 2, 48000, 0, "NONE", ""))
            w.writeframes(random.Random(17).randbytes(192000))
        self.ep = dict(id="demo", title="test", line="A", design_mode="blank", fps=30,
                       audio=dict(target_dur_s=2, external_bgm_wav="audio/room.wav"),
                       publish=dict(bilibili=dict(title="test")))
        self.save()
        self.timeline = p/"src/timeline.json"
        self.shots = [dict(shot_id=k, start_frame=i*30, end_frame=i*30+30,
                           subject_action=k) for i,k in enumerate("ab")]
        self.edit = dict(fps=30, durationFrames=60, shots=self.shots, events={"hit":1.2},
                         segments=[], cues=[dict(t0=0,t1=1,text="line")])

    def save(self):
        studio.write_json(self.project/"episode.json", self.ep)

    def test_remix_preserves_external_edit_across_multiple_runs(self):
        p = self.project
        studio.cmd_audio(p)
        studio.write_json(self.timeline, {**studio.read_json(self.timeline),**self.edit})
        for gain in (-16,-20):
            self.ep["audio"]["bgm_gain_db"] = gain
            self.save()
            self.assertEqual(studio.cmd_status(p)["next"]["stage"],"audio")
            self.assertEqual(studio.cmd_audio(p)["status"],"done")
            doc = studio.read_json(self.timeline)
            self.assertEqual({key:doc.get(key) for key in self.edit}, self.edit)
            self.assertEqual(studio.cmd_audio(p)["status"],"cached")

    def test_linked_production_queue_and_event_positions(self):
        import production
        from edit_map import compile_edit
        p = self.project
        studio.write_json(self.timeline,self.edit)
        studio.write_json(p/"production.json",dict(
            timeline="src/timeline.json", aspect_ratio="16:9", project_id="demo",
            backends={"local":dict(revision="1", fps=[30], aspects=["16:9"],controls=[])},
            shots={key:dict(backend="local") for key in "ab"}))
        def check():
            plan = production.plan(p)
            self.assertEqual([(s["shot_id"],s["status"]) for s in plan["shots"]],
                             [("a","ready"),("b","ready")])
            shots = compile_edit(studio.read_json(self.timeline))["shots"]
            self.assertEqual(shots[1]["events"], [dict(name="hit", frame=36)])
        check()
        studio.cmd_audio(p)
        check()

    def test_detach_and_reattach_keep_imported_segment_timeline(self):
        p = self.project
        edit = dict(fps=30, durationSec=2, cues=self.edit["cues"],
                    segments=[dict(id="intro", t=0), dict(id="turn", t=1)])
        studio.write_json(self.timeline, edit)
        studio.cmd_audio(p)
        track = self.ep["audio"].pop("external_bgm_wav")
        self.save()
        self.assertEqual(studio.cmd_audio(p)["status"], "detached")
        self.ep["audio"]["external_bgm_wav"] = track
        self.save()
        self.assertEqual(studio.cmd_audio(p)["status"], "done")
        actual = studio.read_json(self.timeline)
        self.assertEqual(actual["segments"], edit["segments"])
        self.assertEqual(actual["cues"], edit["cues"])

    def test_managed_mix_needs_matching_render_even_without_init(self):
        p = self.project
        (p/"out").mkdir()
        (p/"out/demo.mp4").write_bytes(b"manual before Studio")
        self.assertIsNone(studio.production_issue(p, self.ep))
        studio.cmd_audio(p)
        self.assertEqual(studio.cmd_status(p)["next"]["stage"], "render")
        with self.assertRaisesRegex(ValueError, "stale Studio render"):
            studio.cmd_audit(p)

    def test_conflicting_clocks_do_not_touch_old_files(self):
        p = self.project
        studio.cmd_audio(p)
        for changes in (dict(durationFrames=61),dict(fps=24),dict(durationSec=1.9)):
            studio.write_json(self.timeline, {**self.edit, **changes})
            before = {f:f.read_bytes() for f in p.rglob("*") if f.is_file()}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                studio.cmd_audio(p,force=True)
            self.assertEqual(before,{f:f.read_bytes() for f in p.rglob("*") if f.is_file()})

    def test_gain_source_and_voice_edits_block_all_release_paths(self):
        import publish_waymark as publisher
        from PIL import Image
        p = self.project
        studio.cmd_audio(p)
        (p/"out").mkdir()
        film = p/"out/demo.mp4"
        film.write_bytes(b"fixture")
        Image.new("RGB",(160,90)).save(p/"out/cover_bili.jpg")
        sheet = p/"check/final_sheet_demo.jpg"
        sheet.parent.mkdir()
        sheet.write_bytes(b"qa")
        studio.save_stage(p,"render", dict(status="done",src_sha=studio._src_tree_sha(p),
                          mp4_sha=studio.sha256_file(film),sheet_sha=studio.sha256_file(sheet)))
        check = lambda: publisher.preflight_check(p,"bilibili")
        self.assertTrue(check()["ok"],check())
        original = self.source.read_bytes()
        for field in ("gain","source","text"):
            if field=="gain":
                self.ep["audio"]["bgm_gain_db"] = -16
            elif field=="source":
                self.source.write_bytes(b"changed")
            else:
                self.ep["tts"] = dict(enabled=True,chunks=[dict(id="line",text="test")])
            self.save()
            with self.subTest(field=field):
                self.assertFalse(check()["ok"])
                with patch.object(studio.subprocess,"run") as run, self.assertRaises(ValueError):
                    studio.cmd_audit(p)
                run.assert_not_called()
                with self.assertRaises(ValueError):
                    studio.cmd_render(p)
            self.ep["audio"].pop("bgm_gain_db",None)
            self.ep.pop("tts",None)
            self.source.write_bytes(original)
            self.save()


if __name__ == "__main__":
    unittest.main()
