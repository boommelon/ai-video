"""No video assets, codecs or graphics packages required."""
import json
import math
from pathlib import Path
import shutil
import subprocess
import unittest

from framing import plan_framing


def box(x, y=25, w=10, h=20, name='actor', **options):
    return dict(id=name,box=[x,y,x+w,y+h],**options)


class Framing(unittest.TestCase):
    def solve(self, frames, **opts):
        spec = dict(source=[200,100],target=[100,100],frames=frames)
        spec.update(opts)
        result = plan_framing(spec)
        self.assertTrue(result['ok'],result['errors'])
        self.assertEqual(len(result['views']),len(frames))
        # Reproject every extremum in target pixels, independently of the solver.
        safe = result['safe']
        last = None
        for f,(items,v) in enumerate(zip(frames,result['views'])):
            for k,key in enumerate(('cx','cy')):
                out = spec['target'][k]
                z = v['z']
                if last and f not in opts.get('cuts',[]):
                    self.assertEqual(z,last['z'])
                    self.assertLessEqual(abs(v[key]-last[key]),
                        opts.get('max_pan',.02*max(spec['source']))+1e-6)
                for item in items:
                    pad = item.get('padding',0)
                    b = item['box']
                    self.assertGreaterEqual((b[k]-v[key])*z+out/2,safe[k]*out+pad-1e-6)
                    self.assertLessEqual((b[k+2]-v[key])*z+out/2,safe[k+2]*out-pad+1e-6)
                    self.assertGreaterEqual((b[3]-b[1])*z,item.get('min_height',0)-1e-6)
            last = v
        return result

    def test_one_frame_prop_forces_full_shot_retreat_not_a_zoom_pulse(self):
        frames = [[box(83+f%2)] for f in range(30)]
        frames[17].append(box(190,name='tip',padding=4,weight=0))
        result = self.solve(frames,safe=[.05,.06,.8,.9],max_pan=0)
        self.assertLess(result['views'][0]['z'],1)
        self.assertGreater(result['shots'][0]['max_padding'][1],0)
        self.assertTrue(all(abs(v['cx']-result['views'][0]['cx'])<1e-7 for v in result['views']))

    def test_future_constraint_moves_through_empty_gap_and_cut_resets(self):
        frames = [[box(0)],[],[],[],[box(190)]]
        follow = self.solve(frames,max_pan=25,allow_padding=False)
        self.assertEqual([round(v['cx']) for v in follow['views']],[50,75,100,125,150])
        cut = self.solve(frames,max_pan=0,cuts=[4],allow_padding=False)
        self.assertEqual([round(v['cx']) for v in cut['views']],[50,50,50,50,150])
        failed = plan_framing(dict(source=[200,100],target=[100,100],frames=frames,
                                   max_pan=24,allow_padding=False))
        self.assertFalse(failed['ok'])
        self.assertEqual(failed['views'],[])
        self.assertEqual(failed['errors'][0]['axis'],'x')

    def test_contradictory_minimum_text_size_and_edge(self):
        req = dict(source=[200,100],target=[100,100],
                   frames=[[box(0),box(175,w=25,name='text',min_height=18)]])
        self.assertFalse(plan_framing(req)['ok'])
        req.update(safe=[.1,0,.9,1],allow_padding=False)
        self.assertEqual(plan_framing(req)['errors'][0]['reason'],'edge_needs_padding')
        req.update(frames=[[box(-5)]],allow_padding=True)
        self.assertEqual(plan_framing(req)['errors'][0]['reason'],'outside_source')
        with self.assertRaises(ValueError):
            plan_framing(dict(req,frames=[[box(math.nan)]]))
        with self.assertRaises(ValueError):
            plan_framing(dict(req,frames=[[box(10),box(20)]]))

    def test_preference_loses_to_required_content_but_breaks_ties(self):
        a = self.solve([[box(90,anchor=[.25,.5])]])
        self.assertAlmostEqual(a['views'][0]['cx'],120)
        b = self.solve([[box(90,anchor=[.25,.5]),box(40,name='subtitle',weight=0)]])
        self.assertAlmostEqual(b['views'][0]['cx'],90)

    def test_keyed_segments_match_dense_including_gaps_and_cut(self):
        prefs = dict(id='label',padding=2,min_height=24,anchor=[.35,.45],weight=2)
        rects = [[20,10,40,30],[40,20,65,45],[60,30,90,60],
                 [50,25,75,50],[40,20,60,40]]
        frames = [[], *[[dict(prefs,box=b)] for b in rects], [],
                  [dict(prefs,box=rects[0])], [box(185,name='label')], []]
        dense = self.solve(frames,cuts=[8])
        sparse = plan_framing(dict(source=[200,100],target=[100,100],frame_count=10,
            cuts=[8],tracks=[
                dict(prefs,keys=[dict(frame=i+1,box=rects[i]) for i in (0,2,4)]),
                dict(prefs,keys=[dict(frame=7,box=rects[0])]),
                dict(id='label',keys=[dict(frame=8,box=[185,25,195,45])])]))
        self.assertEqual(sparse,dense)

    def test_tracks_reject_crossing_even_adjacent_keys_and_ambiguous_inputs(self):
        def track(*indices):
            return dict(id='label',keys=[dict(frame=f,box=[20,10,40,30]) for f in indices])
        spec = dict(source=[200,100],target=[100,100],frame_count=5,cuts=[3])
        for indices in ((0,4),(2,3)):
            with self.assertRaisesRegex(ValueError,'cut 3'):
                plan_framing(dict(spec,tracks=[track(*indices)]))
        for invalid in [dict(tracks=[track(0,2),track(1)]),dict(tracks=[track(1)],frames=[[]]),
                        dict(tracks=[track(0)],frame_count=True),dict(tracks=[]),
                        *(dict(tracks=[track(*indices)]) for indices in
                          ((),(0,0),(2,1),(-1,),(5,),(False,),(1.5,)))]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                plan_framing(dict(spec,**invalid))

    @unittest.skipUnless(shutil.which('node'), 'Canvas integration requires Node')
    def test_canvas_consumer_with_scaled_canvas_and_matte(self):
        result = self.solve([[box(0),box(190,name='right')]],target=[60,120])
        subprocess.run(['node','-e',"""
        const assert = require('node:assert/strict');
        const stage = require('./canvas_stage.js');
        const plan = JSON.parse(require('node:fs').readFileSync(0,'utf8'));
        const args = {framing:plan,width:60,height:120,fps:24,events:[],
          state:()=>({}),skins:{record:()=>{}}};
        assert.throws(()=>stage.create({...args,width:61}));
        assert.throws(()=>stage.create({...args,camera:()=>[]}));
        assert.throws(()=>stage.create({...args,framing:{...plan,ok:false}}));
        const s = stage.create(args);
        const g = {canvas:{width:120,height:240},save(){},restore(){},
          setTransform(a,b,c,d,x,y){this.s=a;this.x=x;this.y=y},
          scale(a,b){this.s*=a},translate(x,y){this.x+=x*this.s;this.y+=y*this.s},
          fillRect(...rect){this.matte=rect},beginPath(){},rect(...r){this.box=r},clip(){}};
        plan.views[0].cx=0;
        s.paint(g,0,'record');
        assert.deepEqual(g.matte,[0,0,60,120]);
        assert.deepEqual(g.box,[0,0,200,100]);
        assert.ok(Math.abs(g.x)<1e-6 && Math.abs(g.y-90)<1e-6 && Math.abs(g.s-.6)<1e-6);
        assert.throws(()=>s.sample(1));
        """],cwd=Path(__file__).parent,input=json.dumps(result),text=True,check=True)


if __name__=='__main__':
    unittest.main()
