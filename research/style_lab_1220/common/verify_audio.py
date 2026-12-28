"""Low-cost mono audio diagnostics for the archived b004 V4 preview, no remix."""
import json, subprocess
from pathlib import Path
import numpy as np
from scipy.signal import correlate
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B=ROOT/'b-vibe/b004-dimension-breakout'
SR=48000
def mono(p):
    return np.frombuffer(subprocess.check_output(['ffmpeg','-loglevel','error','-threads','1','-i',str(p),'-vn','-ar',str(SR),'-ac','1','-f','f32le','-']),'<f4').astype(float)
def run():
    audio=mono(B/'out/b004_v4_clear_preview.mp4')
    glass=mono(ROOT.parent/'video-ops/bakeoff/sfx/impact-sounds/Audio/impactGlass_medium_001.ogg')
    sim=json.loads((B/'comic-remotion/src/v4/simData.json').read_text())
    out=[]
    offsets=np.r_[0,-48:-11,12:49]
    for e in sim['events']:
        if e['type']!='brick_pop':continue
        rate=.88+min(15,e.get('combo',1))*.032
        y=np.interp(np.linspace(0,len(glass)-1,int(len(glass)/rate)),np.arange(len(glass)),glass)
        # Compare the same band-emphasized 80 ms waveform, same ±5 ms search at every offset.
        y=np.diff(y[:3841]); n=len(y)
        start=round(e['t']*SR)-2*SR-240
        x=np.diff(audio[start:start+4*SR+481+n])
        energy=np.r_[0,np.cumsum(x*x)]
        score=correlate(x,y,mode='valid',method='fft')/np.sqrt(np.maximum(1e-18,(energy[n:]-energy[:-n])*(y@y)))
        vals=score[(48+offsets[:,None])*2000+np.arange(481)]
        peaks=vals.max(axis=1)
        out.append(dict(t=e['t'],rate=rate,score=round(peaks[0],5),lag_ms=round((int(vals[0].argmax())-240)/48,4),
                        ties=int(sum(peaks[1:]>=peaks[0])),controls=peaks[1:].round(5).tolist()))
    return out
if __name__=='__main__':
    out=run()
    (HERE/'audio_checks.json').write_text(json.dumps(out))
    print([(r['t'],r['score'],r['lag_ms'],r['ties']) for r in out])
