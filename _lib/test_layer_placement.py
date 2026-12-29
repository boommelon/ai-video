"""A real RGB marker crosses a plate between two safe frames. No external footage."""
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageDraw
import numpy as np

from media_tools import find_ffmpeg
from camera_engine import frames_at_rate
import studio
import production


class Avoidance(unittest.TestCase):
    def cli(self, *args, error=None):
        call = subprocess.run([sys.executable, studio.__file__, self.root, *args],
                              capture_output=True, encoding="utf-8")
        if error:
            self.assertNotEqual(call.returncode,0)
            self.assertIn(error,call.stderr)
        else:
            self.assertEqual(call.returncode,0,call.stderr)
            return json.loads(call.stdout)

    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="标牌 位移 "))).resolve()
        self.size = (180,320)
        self.regions = dict(source=[320,180], target=list(self.size), frames=[])
        self.timeline = dict(fps=24, durationFrames=5, segments=[dict(t=0,id="a",label="marker")],
                             cues=[dict(t0=0,t1=.2,text="位置")])
        studio.write_json(self.root/"src/timeline.json",self.timeline)
        raw = []
        for x in (106,135,160,185,214):
            frame = Image.new("RGB",(320,180),"black")
            box = [x-4,113,x+4,121]
            ImageDraw.Draw(frame).rectangle([x-4,113,x+3,120],fill="red")
            self.regions["frames"].append([dict(id="dot",box=box)])
            raw.append(frame.tobytes())
        self.plate = self.root/"badge.png"
        Image.new("RGBA",(64,32),"blue").save(self.plate)
        subprocess.run([find_ffmpeg(),"-nostdin","-v","error","-f","rawvideo","-s","320x180",
                        "-pix_fmt","rgb24","-framerate","24","-i","pipe:0","-threads","1",
                        "-c:v","libx264","-crf","8","-pix_fmt","yuv420p",self.root/"source.mp4"],
                       input=b"".join(raw),check=True)
        self.layer = dict(asset="title",frame=0,end_frame_exclusive=5,x=.45,y=.65)
        self.spec = dict(timeline="src/timeline.json", project_id="local", aspect_ratio="16:9",
                         backends=dict(local=dict(fps=[24],aspects=["16:9"],controls=[],revision="1")),
                         assets=dict(title=dict(file="badge.png",role="overlay")),
                         shots=dict(a=dict(backend="local")),post_layers={"a":[self.layer]})
        self.save()
        job = self.cli("production","claim","a")["job"]
        self.cli("production","accept",job,"source.mp4","--note","calibration only")

    def save(self):
        studio.write_json(self.root/"production.json", self.spec)
        studio.write_json(self.root/"regions.json",self.regions)

    def picture(self,name,error=None):
        self.save()
        return self.cli("production","picture","--out","public/"+name+".mp4","--size","180","320",
                        "--regions","regions.json", error=error)

    def pixels(self,name):
        with frames_at_rate(self.root/f"public/{name}.mp4",self.size,24,native_start=0) as read:
            rgb = np.stack([np.asarray(read()) for _ in range(5)])
        return [int(v) for v in ((rgb[:,:,:,0]>140) & (rgb[:,:,:,2]<80)).sum(axis=(1,2))]

    def test_crossing_marker_receipt_and_captions_share_layout(self):
        self.picture("fixed")
        fixed_layout = studio.read_json(self.root/"public/fixed.picture.json")["screen"]
        self.assertEqual(fixed_layout["placements"],{})
        self.assertIn("plate a/0",fixed_layout["obstacles"][2])
        self.layer.update(avoid=True)
        self.picture("moved")
        fixed, moved = self.pixels("fixed"), self.pixels("moved")
        self.assertGreater(min(fixed[0],fixed[-1]), 1)
        self.assertEqual(fixed[2],0, fixed)
        self.assertGreater(min(moved),20, moved)
        receipt = "public/moved.picture.json"
        meta = studio.read_json(self.root/receipt)
        screen = meta["screen"]
        self.assertNotEqual(screen["placements"]["a"]["0"]["y"], self.layer["y"])
        self.assertEqual(len(screen["obstacles"]),5)
        result = self.cli("captions","--layout","portrait","--avoid",receipt)
        x,y,r,b = result["layout"]["placements"][0]["box"]
        for frame in screen["obstacles"]:
            for l,t,u,v in frame.values():
                self.assertTrue(b<=t or y>=v or r<=l or x>=u)
        self.assertEqual(self.cli("production","plan")["attempts"],1)
        episode = dict(id="local",fps=24,width=180,height=320,
                       production=dict(picture="public/moved.mp4",regions="regions.json"))
        self.assertIsNone(production.picture_issue(self.root,episode))
        screen["obstacles"][1].clear()
        studio.write_json(self.root/receipt,meta)
        self.assertIn("stale",production.picture_issue(self.root,episode))
        self.cli("captions","--layout","portrait","--avoid",receipt,error="layout changed")

    def test_impossible_no_overwrite_or_new_take(self):
        self.layer.update(avoid=True)
        Image.new("RGBA",self.size,"blue").save(self.plate)
        self.picture("bad",error="no safe placement")
        self.assertFalse((self.root/"public/bad.mp4").exists())
        self.assertEqual(self.cli("production","plan")["attempts"],1)
        self.cli("production","picture","--out","bad.mp4","--size","180","320",error="need --regions")
        self.layer.update(avoid=1)
        self.save()
        self.assertIn("boolean",self.cli("production","plan")["issues"][0])


if __name__ == "__main__":
    unittest.main()
