"""Offline rehearsal -> real initial spec -> production requests on original rigs."""
from argparse import Namespace
from copy import deepcopy
from importlib.util import find_spec
import json
from math import dist
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

import production
from stage_camera import project
from stage_guides import bind_guides
from vibe_preview import digest, encoded, read


ROOT = Path(__file__).resolve().parents[1]
SCENES = ROOT/"docs/staging"


def frames(guide):
    return [d for d in guide["drawings"] for _ in range(d["hold"])]


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.tmp/"运动 studio"
        self.root.mkdir()

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", ROOT/"_lib/studio.py", self.root, "stage", *args],
                                cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr.decode(errors="replace"))
        if ok:
            return json.loads(result.stdout)

    def stage(self, scene, name, size=(640,360), drawings=40, video=False):
        (self.root/"scene.json").write_bytes(encoded(scene))
        report = self.cli("scene.json", "--out", name, "--size", *map(str,size),
                          "--drawings", str(drawings), "--guide-video" if video else "--guides")
        self.assertEqual(report["guides"]["json"], name+"/guides.json")
        return [read(self.root/name/s["file"]) for s in read(self.root/name/"guides.json")["shots"]]

    def initial(self, folder):
        name = folder+"/production.json"
        args = Namespace(board=folder+"/shotlist.json", guides=None)
        if not (self.root/name).exists():
            production.initialize(self.root, name, args)
        spec = read(self.root/name)
        return read(self.root/spec["board"]), spec

    def inspect(self, folder, manifest="guides.json"):
        board, spec = self.initial(folder)
        bind_guides(self.root, board, spec, folder+"/"+manifest)
        self.assertFalse(spec["backends"])
        name = folder+"/bound.json"
        (self.root/name).write_bytes(encoded(spec))
        rows = production.inspect(self.root, name, None)[1]["shots"]
        for row in rows:
            ref, = row["request"]["references"]
            self.assertEqual(ref["role"], "motion")
            self.assertEqual(ref["sha256"], digest(self.root/ref["file"]))
            self.assertEqual(row["status"], "blocked")  # No declared backend.
        return rows

    def changed(self, old, new):
        left, right = self.inspect(old), self.inspect(new)
        changes = [x["shot_id"] for x,y in zip(left,right) if x["key"] != y["key"]]
        for reason in ("motion", "timing"):
            self.assertEqual(changes, [x["shot_id"] for x,y in zip(left,right)
                                       if x["repair"][reason] != y["repair"][reason]])
        self.assertEqual([x["repair"]["identity"] for x in left], [x["repair"]["identity"] for x in right])
        return changes

    def test_handoff_follows_exposures_and_survives_the_cut(self):
        for w,h in ((640,360),(360,640)):
            scene = read(SCENES/"handoff.json")
            first, second = f"take {w}", f"lift {w}"
            guides = self.stage(scene, first, (w,h))
            bundle = read(self.root/first/"bundle.json")
            actual = []
            for guide, shot in zip(guides, bundle["shots"], strict=True):
                offset = shot["start"]
                self.assertEqual(guide["camera"], shot["camera"])
                self.assertEqual([f+offset for f in guide["exposure"]], bundle["exposure"][offset:shot["end"]])
                self.assertEqual([d["frame"] for d in frames(guide)], guide["exposure"])
                actual.extend(frames(guide))
            a,b = "saffron.RWrist","iris.LWrist"
            for f,d in enumerate(actual):
                prop = d["props"]["prop.keepsake"]
                self.assertEqual(prop["grips"], [a] if f < 30 else [a,b] if f < 42 else [b])
                self.assertEqual(prop["attached_to"], a if f < 42 else b)
                points = d["points"]
                source = bundle["frames"][bundle["exposure"][f]]
                self.assertEqual({k:p["xyz_m"] for k,p in points.items()}, source)
                centre = points["prop.keepsake"]
                camera = guides[0 if f < 18 else 1 if f < 48 else 2]["camera"]
                u,v,_ = project(source["prop.keepsake"], camera, w/h)
                self.assertEqual(centre["xy_px"], [u*w,v*h])
                if f in (47,48):
                    # Counterexample: the object keeps following the giver after release.
                    x,y,z = source[a]
                    u,v,_ = project((x+.164,y,z), camera, w/h)
                    error = dist(centre["xy_px"], [u*w,v*h])
                    self.assertEqual(round(error), ((85,88) if w > h else (62,71))[f-47])
                for k in prop["grips"]:
                    r = .08*bundle["actors"][k.split(".")[0]]["size"]
                    self.assertAlmostEqual(dist(centre["xyz_m"], points[k]["xyz_m"]), .08+r)
            self.assertEqual((guides[1]["events"][0]["start"],guides[1]["events"][0]["end"]), (12,24))
            sheet = ET.parse(self.root/first/"guides/S02.svg")
            self.assertEqual(len(sheet.findall("{*}svg")), len(guides[1]["drawings"]))
            self.assertIn("F42   +24", "".join(sheet.getroot().itertext()))
            scene["events"][0]["point"][1][1][1] = 1.16
            lifted = self.stage(scene, second, (w,h))
            self.assertEqual(sum(x["points"] != y["points"]
                                 for x,y in zip(frames(guides[1]),frames(lifted[1]))), 9)
            self.assertEqual(self.changed(first, second), ["S02"])
            board, spec = self.initial(first)
            with self.assertRaises(ValueError):
                bind_guides(self.root, board, spec, second+"/guides.json")

    def test_reaction_and_real_elbow_carryover(self):
        for mode, changes in (("authored",["S01"]), ("relax",["S01","S02"])):
            scene = dict(read(SCENES/"parry.json"), elbows=mode)
            base = self.stage(scene, mode)
            scene["actors"]["jade"]["root"][2][1][0] = .57
            reverse = self.stage(scene, mode+"2")
            self.assertEqual(self.changed(mode,mode+"2"), changes)
            for guide,sign in ((base,1),(reverse,-1)):
                first, middle = map(frames, guide[:2])
                hip = [first[f]["points"]["jade.Hip"]["xyz_m"][0] for f in (16,20)]
                self.assertGreater((hip[1]-hip[0])*sign,.06)
                self.assertLess(first[20]["interactions"]["catch"]["residual_m"], 1e-8)
                self.assertIn("jade.LWrist", middle[33-26]["witness"]["touching"])
                for f in range(32,35):
                    miss = middle[f-26]["interactions"]["dodge"]
                    self.assertGreater(miss["hand_gap_m"],0)
                    self.assertNotIn("target",miss)
            if mode == "relax":
                elbows = [frames(g[1])[0]["points"]["jade.RElbow"]["xyz_m"] for g in (base,reverse)]
                self.assertAlmostEqual(dist(*elbows),.03337,places=5)

    def test_acted_variations_bind_only_affected_shots_and_carry_true_owner(self):
        scene_dir = self.root/"docs/staging"
        scene_dir.mkdir(parents=True)
        for base in ("feint", "handoff"):
            shutil.copyfile(SCENES/(base+".json"), scene_dir/(base+".json"))
        for choice in ("accept","refuse","yield","resist"):
            path = choice+".json"
            shutil.copyfile(SCENES/"acting"/path,self.root/path)
            self.cli(path,"--drawings","40","--guides","--out",choice)
            second = read(self.root/choice/"guides/S02.json")
            third = read(self.root/choice/"guides/S03.json")
            self.assertEqual(second["acting"]["choice"],choice)
            self.assertEqual(third["acting"]["choice"],choice)
            if choice in ("accept","refuse"):
                expected = "iris.LWrist" if choice=="accept" else "saffron.RWrist"
                self.assertEqual(second["events"][0]["transfer"],27 if choice=="accept" else None)
                for f in frames(third):
                    self.assertEqual(f["props"]["prop.keepsake"]["attached_to"],expected)
        for left,right in (("accept","refuse"),("resist","yield")):
            self.assertEqual(self.changed(left,right),["S02","S03"])

    def test_feint_camera_and_timing(self):
        scene = read(SCENES/"feint.json")
        old = self.stage(scene,"old",drawings=72)
        self.assertEqual(old[0]["events"][0]["kind"], "miss")
        scene["cameras"]["trap"]["fov"] += 1
        new = self.stage(scene,"new",drawings=72)
        self.assertEqual(self.changed("old","new"),["S02"])
        self.assertNotEqual(frames(old[1])[10]["points"]["anvil.RAnkle"]["xy_px"],
                            frames(new[1])[10]["points"]["anvil.RAnkle"]["xy_px"])
        self.stage(scene,"holds")
        self.assertEqual(self.changed("new","holds"),["S01","S02","S03"])
        scene["fps"] = 25
        self.stage(scene,"faster",drawings=72)
        self.assertEqual(self.changed("new","faster"),["S01","S02","S03"])

    def test_matching_board_pins_and_failures_are_atomic(self):
        self.stage(read(SCENES/"handoff.json"),"out")
        board, spec = self.initial("out")
        initial = deepcopy(spec)
        manifest = "out/guides.json"
        for path in (str(self.root/manifest), "../guides.json"):
            with self.assertRaises(ValueError):
                bind_guides(self.root,board,spec,path)
        for key, value in (("shot_id","S07"),("end_frame",17),("camera",{})):
            other = deepcopy(board)
            other["shots"][0][key] = value
            with self.assertRaises(ValueError):
                bind_guides(self.root,other,spec,manifest)
        tampered = read(self.root/manifest)
        tampered["shots"].reverse()
        (self.root/"out/reordered.json").write_bytes(encoded(tampered))
        with self.assertRaises(ValueError):
            bind_guides(self.root,board,spec,"out/reordered.json")
        edited = deepcopy(spec)
        edited["shots"]["S01"]["refs"] = ["character"]
        bind_guides(self.root,board,edited,manifest)
        self.assertEqual(edited["guides"], manifest)
        self.assertEqual(edited["shots"]["S01"]["refs"], ["character","motion-S01"])
        self.stage(read(SCENES/"feint.json"),"other")
        edited["board"] = "other/shotlist.json"
        (self.root/"stale.json").write_bytes(encoded(edited))
        with self.assertRaisesRegex(ValueError, "manifest"):
            production.plan(self.root,"stale.json")
        self.inspect("out")
        file = self.root/"out/guides/S03.json"
        file.write_bytes((self.root/"out/guides/S02.json").read_bytes())
        with self.assertRaisesRegex(ValueError,"digest"):
            bind_guides(self.root,board,spec,manifest)
        self.assertEqual(spec,initial)
        rows = production.plan(self.root,"out/bound.json")["shots"]
        self.assertEqual([len(row["issues"]) for row in rows], [1,1,2])
        self.cli("scene.json","--guides",ok=False)
        self.cli("scene.json","--guides","--out","../bad",ok=False)
        self.cli("scene.json","--guide-video","--size","321","180","--out","broken",ok=False)
        self.assertFalse((self.root/"broken").exists())

    def test_escaping_asset_link(self):
        self.stage(read(SCENES/"feint.json"),"take")
        board, spec = self.initial("take")
        path = self.root/"take/guides/S01.json"
        dest = path.rename(self.tmp/"other.json")
        try:
            path.symlink_to(dest)
        except OSError:
            self.skipTest("file symlinks unavailable")
        with self.assertRaises(ValueError):
            bind_guides(self.root,board,spec,"take/guides.json")

    @unittest.skipUnless(find_spec("PIL") and (shutil.which("ffmpeg") or find_spec("imageio_ffmpeg")),
                         "requires Pillow and FFmpeg")
    def test_silent_video_on_native_clock(self):
        from action_select_media import inspect_video
        from stage_render import _ffmpeg
        guides = self.stage(read(SCENES/"handoff.json"), "film", (320,180), video=True)
        self.stage(read(SCENES/"handoff.json"), "plain", (320,180))
        self.assertEqual(self.changed("plain","film"), [])
        rows = self.inspect("film", "guides-video.json")
        for row, guide, count in zip(rows, guides, (18,30,24), strict=True):
            path = self.root/row["request"]["references"][0]["file"]
            self.assertEqual(inspect_video(path,24,"16:9"), (count,(320,180)))
            self.assertIn(digest(path.with_suffix(".json")).encode(),path.read_bytes())
            decoded = subprocess.run([_ffmpeg(),"-hide_banner","-i",path,"-pix_fmt","rgb24",
                                      "-f","rawvideo","-"], check=True,capture_output=True)
            self.assertNotIn(b"Audio:",decoded.stderr)
            for f,drawing in enumerate(frames(guide)):
                x,y = map(round, drawing["points"]["prop.keepsake"]["xy_px"])
                index = ((f*180 + y)*320 + x)*3
                red, green, blue = decoded.stdout[index:index+3]
                self.assertLess(red+60, min(green,blue), (guide["shot_id"], f))


if __name__ == "__main__":
    unittest.main()
