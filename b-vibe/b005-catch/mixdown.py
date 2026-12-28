"""PC only. Dry score -> contact bus -> peak control -> measured gain."""
import numpy as np
from scipy.io import wavfile
from motion import *
from foley import sounds
from contact_mix import mix
from audio_anatomy import measure_loudness,analyze_audio

sr,dry=wavfile.read('score.wav')
assert sr==48000 and len(dry)==N*sr//FPS
pcm,rows=mix(dry/32768.,contacts(),sounds(sr),fps=FPS,sr=sr)
assert all(r['status']=='mixed' and not r['tail_trimmed'] for r in rows)
Path('contacts.json').write_text(json.dumps(rows,indent=2),'utf8')
gain=2.
for i in range(8):
    out=.66*np.tanh(pcm*gain/.66)
    wavfile.write('mix.wav',sr,np.round(out*32767).astype('int16'))
    stats=measure_loudness('mix.wav')
    print(i,gain,stats)
    if abs(stats['lufs']+14)<.17:break
    gain*=10**((-14-stats['lufs'])/18)
assert -14.5<=stats['lufs']<=-13.5 and stats['true_peak_dbfs']<=-2.0
for fn in ('score.wav','mix.wav'):
    rep,_,_=analyze_audio(fn,max_drops=None)
    Path(fn+'.json').write_text(json.dumps({k:v for k,v in rep.items() if not k.startswith('_')},indent=2),'utf8')
    print(fn,rep['onsets_s'])

