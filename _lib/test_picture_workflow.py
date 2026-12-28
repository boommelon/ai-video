"""Six temporary gray markers through the Studio CLI, no generated footage."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch
from PIL import Image

import production
from test_production_media import MarkerFixture
import studio


class Workflow(MarkerFixture, unittest.TestCase):
    def cli(self, *args, error=None):
        call = subprocess.run([sys.executable, studio.__file__, str(self.root), *args],
                              capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(call.returncode, 0)
            self.assertIn(error, call.stderr)
            return
        self.assertEqual(call.returncode, 0, call.stderr)
        return json.loads(call.stdout)

    def test_public_picture_and_independent_overlay(self):
        ep = dict(id="test",width=64,height=36,fps=24,design_mode="blank",
                  production=dict(picture="public/base.mp4"))
        studio.write_json(self.root/"episode.json",ep)
        doc = dict(fps=24,durationFrames=6,segments=[dict(t=0,id="a",label="first"),
                                                   dict(t=.125,id="b",label="second")])
        studio.write_json(self.root/"src/timeline.json",doc)
        self.cli("production","init","--timeline","src/timeline.json","--aspect","16:9")
        self.assertIn("未登记后端",self.cli("production","plan")["issues"][0])
        spec_path = self.root/"production.json"
        spec = studio.read_json(spec_path)
        spec["backends"]["local"] = dict(revision="1",fps=[24],aspects=["16:9"],controls=[])
        for shot in spec["shots"].values():
            shot["backend"] = "local"
        studio.write_json(spec_path,spec)
        for sid, start in (("a",0),("b",3)):
            job = self.cli("production","claim",sid)["job"]
            self.cli("production","accept",job,self.source.name,"--start",str(start),"--note","markers")
        cmd = ("production","picture","--size","64","36","--out","public/base.mp4")
        self.assertEqual(self.cli(*cmd)["frames"],6)
        self.assertEqual(self.cli("next")["next"]["stage"],"render")
        path = self.root/ep["production"]["picture"]
        first = production.digest(path)
        master = self.root/"out/test.mp4"
        master.parent.mkdir()
        master.write_bytes(b"legacy")
        self.assertEqual(studio.cmd_status(self.root)["next"]["stage"], "render")
        with self.assertRaisesRegex(ValueError, "stale production"):
            studio.cmd_audit(self.root)
        with patch.object(studio, "_require_render_host"):
            studio.cmd_render(self.root)
        self.assertEqual(production.digest(master),first)
        self.assertEqual(studio.cmd_render(self.root)["status"], "cached")
        self.assertIsNone(studio.production_issue(self.root,ep))
        image = self.root/"layer.png"
        Image.new("RGBA",(16,16),"red").save(image)
        spec["assets"]["mark"] = dict(role="overlay",file=image.name)
        spec["post_layers"]["b"] = [dict(asset="mark",frame=0,end_frame_exclusive=1)]
        studio.write_json(spec_path,spec)
        self.assertEqual(self.cli("next")["next"]["stage"],"production")
        self.cli(*cmd,error="already exists")
        self.cli(*cmd,"--replace")
        second = production.digest(path)
        self.assertNotEqual(first,second)
        self.assertEqual(len(self.cli("production","history")),2)
        self.assertEqual(self.cli("next")["next"]["stage"],"render")
        regions = dict(source=[64,36],target=[36,64], frame_count=6, tracks=[
            dict(id="label",keys=[dict(frame=f,box=[24,12,40,24]) for f in pair])
            for pair in [[0,2],[3,5]]])
        studio.write_json(self.root/"boxes.json",regions)
        self.cli("production","picture","--size","36","64","--regions","boxes.json",
                 "--out","public/vertical.mp4")
        ep.update(width=36,height=64,production=dict(picture="public/vertical.mp4",regions="boxes.json"))
        studio.write_json(self.root/"episode.json", ep)
        self.assertIsNone(production.picture_issue(self.root,ep))
        regions["tracks"][1]["keys"][0]["box"] = [0,5,12,12]
        studio.write_json(self.root/"boxes.json",regions)
        self.assertIn("stale",production.picture_issue(self.root,ep))
        self.assertEqual(production.plan(self.root)["attempts"],2)
        spec["post_layers"]["b"][0]["x"] = 1
        studio.write_json(spec_path,spec)
        self.cli(*cmd,"--replace",error="outside frame")
        self.assertEqual(production.digest(path),second)
        path.write_bytes(b"other")
        self.cli(*cmd,"--replace",error="cannot replace")
        self.assertEqual(path.read_bytes(),b"other")

    def test_direct_mux_uses_mix_clock_and_rejects_short_audio(self):
        import production_delivery
        from media_tools import find_ffmpeg
        from canvas_delivery import decode
        ep = dict(id="audio",width=64,height=36,fps=24,production=dict(picture="public/input.mp4"))
        picture = self.root/"public/input.mp4"
        picture.parent.mkdir()
        subprocess.run([find_ffmpeg(),"-nostdin","-v","error","-f","lavfi","-i",
                        "color=gray:size=64x36:rate=24","-frames:v","24","-threads","1",
                        "-c:v","libx264",str(picture)],check=True)
        studio.write_json(picture.with_suffix(".picture.json"),dict(frames=24))
        studio.write_json(self.root/"src/timeline.json",dict(hasAudio=True,audioFile="tone.wav"))
        for frames in [24000,48000]:
            subprocess.run([find_ffmpeg(),"-nostdin","-v","error","-y","-f","lavfi","-i",
                            "anoisesrc=seed=7:sample_rate=48000","-af",f"atrim=end_sample={frames}",
                            "-ac","2",str(picture.parent/"tone.wav")],check=True)
            if frames == 24000:
                with self.assertRaisesRegex(ValueError,"short mix"):
                    production_delivery.deliver(self.root,ep,self.dest)
                self.assertFalse(self.dest.exists())
            else:
                production_delivery.deliver(self.root,ep,self.dest)
                self.assertGreaterEqual(len(decode(self.dest)),48000)

    def test_frame_plan_file_is_not_written_on_conflict(self):
        spec = dict(source=[300,100],target=[100,100],frames=[
            [dict(id="mark",box=[0,20,300,80])]])
        studio.write_json(self.root/"marks.json",dict(spec,allow_padding=False))
        cmd = ("frame-plan","marks.json","--out","path.json")
        self.assertFalse(self.cli(*cmd)["ok"])
        self.assertFalse((self.root/"path.json").exists())
        studio.write_json(self.root/"marks.json",spec)
        self.assertEqual(self.cli(*cmd),studio.read_json(self.root/"path.json"))


if __name__ == "__main__":
    unittest.main()
