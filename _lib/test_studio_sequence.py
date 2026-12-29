"""Cross-PR calibration through the public CLI. No network, historical media or viewers."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import wave

from vibe_preview import digest, encoded, read

LIB = Path(__file__).resolve().parent
FEATURES = ("stage_guides", "shot_roll", "take_ingest", "caption_placement", "insert_edit",
            "cover_edits", "speech_marks", "screening")


@unittest.skipUnless(all((LIB/(s+".py")).is_file() for s in FEATURES),
                     "requires the integrated capture, editing, voice, layout, cover and screening changes")
class StudioSequence(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="串联 校准 "))).resolve()
        for name in ("parry.json","exchange-brief.json"):
            shutil.copyfile(LIB.parent/"docs/staging"/name,self.root/name)
        for name in ("audio/chunks","src","public"):
            (self.root/name).mkdir(parents=True)

    def cli(self, *args):
        result = subprocess.run([sys.executable, LIB/"studio.py", self.root, *args],
                                capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)

    def write(self, name, value):
        (self.root/name).write_bytes(encoded(value))

    def voice_clock(self):
        import numpy as np
        stamps = {}
        for name, at in (("first",2400),("reply",2000)):
            path = self.root/"audio/chunks"/f"{name}.wav"
            raw = np.zeros(12000,dtype="<i2")
            raw[at:11000] = np.random.default_rng(at).integers(-2800,2800,11000-at)
            with wave.open(str(path),"wb") as audio:
                audio.setparams((1,2,24000,0,"NONE",""))
                audio.writeframes(raw.tobytes())
            stamps[name] = dict(wav_sha256=digest(path),stamps=[dict(c="开",t0=at/24000,t1=11000/24000)])
        self.write("audio/marks.json", stamps)
        ep = dict(id="signal", title="刻度校准", line="A", design_mode="blank", fps=24, width=180, height=320,
                  tts=dict(enabled=False,chunks=[dict(id="first",text="开",gap_after=.5),
                                                  dict(id="reply",text="开",gap_after=1.5)]),
                  audio=dict(bgm_style="none",lead_in_sec=0,speech_marks="audio/marks.json",
                             segments=[dict(id="S01",t=0),dict(id="S02",anchor=dict(chunk="reply")),
                                       dict(id="S03",fixed_t=44/24)],
                             beats=[dict(kind="light",anchor=dict(match="开",occurrence=2))],
                             sfx=[dict(segment="S02",kind="ui_click",pan=1)],
                             cues=[dict(match=dict(chunk=k),display="开") for k in stamps]))
        self.write("episode.json",ep)
        self.cli("audio")
        edit = self.cli("edit-map")
        self.assertEqual([s["start"] for s in edit["shots"]],[0,26,44])
        self.assertEqual(edit["shots"][1]["events"][0]["frame"],26)
        return ep

    def ingest_roll(self):
        import numpy as np
        from PIL import Image
        from test_insert_edit_media import write_clip

        self.cli("stage","parry.json","--brief","exchange-brief.json","--guides",
                 "--drawings","40","--out","stage")
        self.cli("production","init","--board","stage/shotlist.json","--guides",
                 "stage/guides.json","--handles","0","0")
        spec = read(self.root/"production.json")
        spec["backends"]["test"] = dict(revision="1",fps=[24],aspects=["16:9"],controls=["motion"],
                                        max_shots=3,durations_s=[4,6,8])
        for shot in spec["shots"].values():
            shot["backend"] = "test"
        Image.new("RGBA",(44,18),"blue").save(self.root/"plate.png")
        spec["assets"]["title"] = dict(role="overlay",file="plate.png")
        spec["post_layers"]["S02"] = [dict(asset="title",x=.45,y=.65,frame=0,end_frame_exclusive=18,avoid=True)]
        self.write("production.json",spec)
        ids = ["S01","S02","S03"]
        paper = self.cli("production","roll",*ids)
        result = self.cli("production","roll",*ids,"--claim","--expect",paper["plan_sha256"])
        events = {s["shot_id"]:s["events"][0] for s in result["request"]["shots"]}
        # Fixed original exposures, independent of the calculated output map.
        pins = [18,29,40]
        raw = np.full((64,180,320),25,np.uint8)
        raw[pins,108:122,150:164] = 233
        write_clip(self.root/"return.mp4",raw,16)
        converted = self.cli("production","ingest","return.mp4","--from-fps","16","--fps","24",
                             "--size","320","180","--pin",*map(str,pins),"--out","prepared.mp4")
        exposure = read(self.root/converted["receipt"])["source_ordinals"]
        self.assertEqual(len(exposure),96)
        for sid, pin in zip(ids,pins,strict=True):
            event = events[sid]
            self.assertEqual(exposure[event["frame"]],pin)
            self.cli("production","accept",result["jobs"][sid],"prepared.mp4","--match",
                     event["name"],str(event["frame"]),"--note","calibration marker")

    def test_from_rehearsal_and_voice_through_two_versions(self):
        import numpy as np
        from action_select_media import inspect_video
        from camera_engine import frames_at_rate
        from canvas_delivery import decode
        from test_insert_edit_media import write_clip

        ep = self.voice_clock()
        self.ingest_roll()
        self.write("regions.json",dict(source=[320,180],target=[180,320],
                   frames=[[dict(id="dial",box=[147,105,167,124])] for _ in range(72)]))
        pic = self.cli("production","picture","--regions","regions.json",
                       "--out","public/vertical.mp4","--size","180","320")
        self.assertEqual(pic["frames"],72)
        caps = self.cli("captions","--layout","portrait","--avoid","public/vertical.picture.json",
                        "--out","out/checked.vtt")
        self.assertEqual(len(caps["layout"]["placements"]),2)
        with frames_at_rate(self.root/"public/vertical.mp4",(180,320),24,native_start=0) as take:
            active = [i for i in range(72) if np.max(np.asarray(take())[:,:,0])>190]
        self.assertEqual(active,[15,16,32,48,49])

        alt = np.full((24,320,180),95,np.uint8)
        alt[7,80:110,65:95] = 220
        write_clip(self.root/"alt.mp4",alt,24)
        for name, after in (("early",2),("late",8)):
            self.write("cut.json",dict(inserts=[dict(event="light",file="alt.mp4",
                                                       source_frame=7,before=3,after=after)]))
            args = ["recut","--inserts","cut.json","--video","public/vertical.mp4",
                    "--mix","public/mix_signal.wav"]
            preview = self.cli(*args)
            self.cli(*args,"--expect-plan",preview["plan_sha256"],"--out",name)
            self.assertEqual(inspect_video(self.root/name/"recut.mp4",24,"9:16"),(72,(180,320)))
        np.testing.assert_array_equal(decode(self.root/"early/recut.mp4"),decode(self.root/"late/recut.mp4"))
        ep["output_mp4"] = "late/recut.mp4"
        ep["cover"] = dict(theme="dark",timeline="late/timeline.json",headline="校准",platforms=["xhs","douyin"],
                           pick=dict(shot="S02",event="light"),variants={"douyin":dict(pick=dict(window=[2,4]))})
        self.write("episode.json",ep)
        cover = self.cli("cover","--plan")["selections"]
        self.assertEqual([cover[k]["frame"] for k in ("xhs","douyin")],[26,29])
        self.write("compare.json",dict(source="calibration",versions={"long":"late/recut.mp4",
                   "short":"early/recut.mp4"},fps=24,sound=True,question="在哪里？",
                   options=["左","右"],answer=1,change="hold"))
        self.cli("screen","pack","compare.json","--slots","2","--out","trial.screening")
        results = self.cli("screen","report","trial.screening")
        self.assertEqual((results["returned"],len(results["missing"])),(0,2))


if __name__ == "__main__":
    unittest.main()
