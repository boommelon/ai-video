import unittest,tempfile,json,subprocess
from pathlib import Path
import numpy as np
from PIL import Image
import camera_plan as cp,camera_engine as ce,studio
class TestCamera(unittest.TestCase):
 def test_default_and_isolation(self):
  for ep in ({'line':'A'}, {'line':'A','design_mode':'blank','audit_profile':'tier1_only'},
             {'line':'A','design_mode':'adaptive','audit_profile':'tier1_only'}):
   self.assertFalse(studio.camera_enabled(ep))
   self.assertFalse(studio.camera_enabled(dict(ep,camera=False)))
   self.assertTrue(studio.camera_enabled(dict(ep,camera=True)))
   self.assertFalse(studio.camera_enabled(dict(ep,line='B',camera=True)))
   self.assertFalse(studio.camera_enabled(dict(ep,camera=True,width=1080,height=1920)))
  self.assertFalse(studio.camera_enabled({'line':'A','camera':True,'audit_profile':'tier1_only'}))
 def test_static(self):
  a=np.zeros((50,8,8,3),dtype=np.uint8)
  a[20:]=255
  self.assertEqual(cp.intervals(a,10),[[0,2],[3,5]])
 def test_align(self):
  points=cp.schedule(32,[(2.8,'stress','四点'),(6.1,'turn','但')])
  self.assertEqual([x['t'] for x in points[:2]],[2.8,6.1])
  self.assertTrue(all(2.4999<=v<=4.5001 for v in np.diff([0]+[x['t'] for x in points])))
 def test_foley(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'test.wav'
   ce.foley([dict(action='impact',foley='hit',t=1)],2,f)
   with ce.wave.open(str(f)) as stream:y=np.frombuffer(stream.readframes(96000),np.int16)
   self.assertFalse(y[:48000].any())
   self.assertTrue(y[48000:50000].any())
 def test_local_video(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);src=p/'test.mp4';out=p/'fixed.mp4'
   subprocess.run([ce.FF,'-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=10:duration=10','-f','lavfi','-i','sine=d=10','-c:v','libx264','-c:a','aac',str(src)],check=True)
   tl=p/'timeline.json';tl.write_text(json.dumps(dict(width=320,height=180,fps=10,durationSec=10,cues=[])))
   plan=cp.surgery([dict(metric='v_static_ratio',rule='<=0.6',value=.8)],10,[[2,8]],[(5.5,'stress','测试')],2,10)
   cp.emit(plan,p/'test.json')
   sheet=p/'test.surgery.json'
   self.assertIn('00:05.50',(p/'test.surgery.md').read_text())
   ce.render(src,out,tl,sheet=sheet)
   def decode(f):
    return np.frombuffer(subprocess.check_output([ce.FF,'-v','error','-i',str(f),'-f','rawvideo','-pix_fmt','gray','-']),np.uint8).reshape(100,-1).astype(float)
   change=np.abs(decode(src)-decode(out)).mean(1)
   self.assertLess(change[:20].mean(),3)
   self.assertGreater(change[55:78].mean(),8)
   self.assertLess(change[80:].mean(),3)
   self.assertIsNone(ce.locate(plan['edits'],8))
   self.assertEqual(ce.locate(plan['edits'],5.6)['action'],'zoom')
