"""No drawing, encoding or browser needed. Run with unittest from _lib."""
from pathlib import Path
import io
import json
import subprocess
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np

from canvas_audio import SR, track
from canvas_delivery import check_pair, event_peaks, packet_clock, repeat_size
from canvas_render import pipeframes

HERE = Path(__file__).resolve().parent


class StageTests(unittest.TestCase):
    def js(self, code):
        subprocess.run(['node', '-e', """'use strict';
            const assert = require('node:assert/strict');
            const CanvasStage = require('./canvas_stage.js');
            """+code], cwd=HERE, check=True)

    def test_edges_overlap_and_empty_queue(self):
        self.js("""
        for(const [w,h] of [[540,960],[1920,1080]]) {
          const lens=(t,c)=>CanvasStage.lens(t,c,w,h);
          assert.deepEqual(lens(0,[]),{cx:w/2,cy:h/2,z:1});
          const cues=[[0,1,2,3,2,-1000,5000],[1,2,3,4,3,5000,-1000]];
          for(let j=0;j<=120;j++){
            const {cx,cy,z}=lens(j/30,cues);
            assert.ok(cx>=w/2/z && cx<=w-w/2/z && cy>=h/2/z && cy<=h-h/2/z);
          }
          assert.equal(lens(2,cues).z,4);
          assert.deepEqual(lens(4,cues),lens(0,[]));
          assert.throws(()=>lens(2,[[0,2,1,4,1,0,0]]));
          assert.throws(()=>lens(2,[[0,1,2,4,.99,0,0]]));
        }""")

    def test_state_cannot_be_changed_by_skin(self):
        self.js("""
        const events=[{x:1}], g={canvas:{width:1080,height:1920},depth:0,
          save(){this.depth++},restore(){this.depth--},setTransform(){},scale(){},translate(){}};
        const scene=CanvasStage.create({width:540,height:960,fps:30,events,
          state:(e,t)=>Object.freeze({e,t,pose:{x:3}}),skins:{
            bad:(g,s)=>s.e[0].x++, nested:(g,s)=>s.pose.x++, good:(g,s)=>assert.equal(s.e[0].x,1)
          }});
        events[0].x=9;
        assert.throws(()=>scene.paint(g,1,'bad'),TypeError);
        assert.throws(()=>scene.paint(g,1,'nested'),TypeError);
        assert.equal(scene.paint(g,30,'good').time,1);
        assert.equal(g.depth,0);
        assert.throws(()=>scene.sample(.5));
        assert.throws(()=>scene.paint(g,1,'missing'));
        """)

    def test_existing_solo_skins_share_all_frames(self):
        lab = HERE.parent/'b-vibe/lab-bridge'
        self.js("""
        const g={canvas:{width:1080,height:1920},save(){},restore(){},setTransform(){},scale(){},translate(){}};
        const document={getElementById:()=>({getContext:()=>g})};
        let painted;
        function frost(ctx,data,view){painted=['frost',data,view]}
        function pixel(ctx,data,view){painted=['pixel',data,view]}
        """+(lab/'score.js').read_text()+(lab/'draw.js').read_text()+"""
        const a=stageFor(0), b=stageFor(2);
        assert.equal(a,b);
        for(let i=0;i<300;i++){
          const shot=frameAt(0,i/30);
          assert.equal(shot.frame,i);
          assert.deepEqual(painted,['frost',shot.data,shot.view]);
          assert.deepEqual(frameAt(2,i/30),shot);
          assert.deepEqual(painted,['pixel',shot.data,shot.view]);
        }
        for(const node of a.events.nodes) {
          const s=a.sample(node.f).data;
          assert.ok(Math.abs(s.x-node.x)<1e-6 && Math.abs(s.y-node.y)<1e-6);
        }
        """)


class DeliveryTests(unittest.TestCase):
    def test_repeat_detection_aspect(self):
        for source, expected in [((540,960), (90,160)), ((1920,1080), (160,90)),
                                 ((640,480), (160,120)), ((720,720), (160,160))]:
            self.assertEqual(repeat_size(*source), expected)

    def test_transients_and_bad_offsets(self):
        pcm, put = track(1)
        hit = np.ones(240)
        put(.2, hit, .4, -1)
        put(.29, hit, 1, 1)
        self.assertEqual([r['offset_ms'] for r in event_peaks(pcm, [.2, .29, .2])], [2.5, 2.5])
        for bad in ([.1], [.7], [1.1]):
            with self.assertRaises(ValueError):
                event_peaks(pcm, bad)
        with self.assertRaises(ValueError):
            event_peaks(np.ones_like(pcm), [.2])

    def test_clip_early_and_late_events(self):
        pcm, put = track(.01)
        put(-2/SR, np.array([1., 2., 3.]), 1, -1)
        put(.01-1/SR, np.ones(3), .5, 1)
        self.assertEqual((pcm[0, 0], pcm[-1, 1]), (3, .5))
        self.assertFalse(pcm[1:-1].any())

    def test_original_packet_clock(self):
        log = """#tb 0: 1/30
#media_type 0: video
#dimensions 0: 960x540
#tb 1: 1/48000
#media_type 1: audio
#sample_rate 1: 48000
#channel_layout_name 1: stereo
0, 0, 1, 1
0, 1, 0, 1
1, 0, 0, 1024
1, 1024, 1024, 1024
1, 2048, 2048, 1024
1, 3072, 3072, 128
"""
        self.assertEqual(packet_clock(log, 2, 30)['audio_seconds'], 2/30)
        for bad in ('0, 1, 0, 1', '1, 1024, 1024, 1024', 'stereo'):
            with self.assertRaises(ValueError):
                packet_clock(log.replace(bad, ''), 2, 30)

    def test_pair_audio_and_preview_gates(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'preview.mp4'
            p.write_bytes(b'\0\0\0\x08moov\0\0\0\x08mdat')
            master = dict(lufs=-15.5, tp=-1., width=1920, height=1080, fps=30, frames=60,
                          faststart=True, audio='same')
            small = dict(master, width=960, height=540)

            def check(a, b):
                check_pair(a, b, p, 60, 30, (960, 540))

            check(master, small)
            for a, b in [(dict(master, tp=-.99), small), (master, dict(small, audio='other')),
                         (master, dict(small, lufs=-12.49)), (dict(master, width=1900), small)]:
                with self.assertRaises(ValueError):
                    check(a, b)
            with p.open('ab') as f:
                f.truncate(3_000_001)
            with self.assertRaises(ValueError):
                check(master, small)

    def test_stream_rejects_out_of_order_requests(self):
        jpeg = b'\xff\xd8payload\xff\xd9'
        case = self

        class Page:
            def goto(self, url):
                self.url = url

            def add_script_tag(self, content):
                pass

            def evaluate(self, script, args):
                for k, payload in [(1, jpeg), (0, jpeg[:-1])]:
                    with case.assertRaises(HTTPError) as cause:
                        urlopen(self.url+'/'+str(k), payload, timeout=2)
                    cause.exception.close()
                with urlopen(self.url+'/0', jpeg, timeout=2) as response:
                    case.assertEqual(response.status, 204)

                with case.assertRaises(HTTPError) as cause:
                    urlopen(self.url+'/0', jpeg, timeout=2)
                cause.exception.close()

        def render_one(size):
            page = Page()
            page.stdin = io.BytesIO()
            pipeframes(page, '', 0, 1, 30, page, size)
            return page.stdin.getvalue()

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(render_one, [(1080,1920), (1920,1080)])), [jpeg, jpeg])

    def test_png_transport_stops_on_first_wrong_scene_frame(self):
        # Execute the actual browser-side loop with a 30 fps scene driven at 24 fps.
        png = b'\x89PNG\r\n\x1a\npayload\x00\x00\x00\x00IEND\xaeB`\x82'

        class Page:
            def goto(self, url):
                self.url = url

            def add_script_tag(self, content):
                pass

            def evaluate(self, script, args):
                setup = f"""
                const location={{href:{json.dumps(self.url)}}};
                const frameAt=(i,t)=>({{frame:Math.round(t*30)}});
                const cv={{toBlob(resolve,mime){{
                    require('node:assert/strict').equal(mime,'image/png');
                    resolve(Buffer.from('{png.hex()}','hex'));
                }}}};
                """
                result = subprocess.run(['node', '-e', setup+f'({script})({json.dumps(args)})'],
                                        capture_output=True, text=True, timeout=10)
                if result.returncode:
                    raise RuntimeError(result.stderr)

        page = Page()
        page.stdin = io.BytesIO()
        with self.assertRaisesRegex(RuntimeError, 'expected frame 2, scene drew 3'):
            pipeframes(page, '', 0, 4, 24, page, (540, 960), frame_format='png')
        self.assertEqual(page.stdin.getvalue(), png*2)
