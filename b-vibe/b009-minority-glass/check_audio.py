from render import mix,anchors,KEY
from canvas_delivery import run,normalize,event_peaks,audit
import numpy as np
import json
from pathlib import Path
mix(None,0,KEY,21)
normalize(KEY,630,30)
audio=np.frombuffer(run('-i',KEY+'.m4a','-f','f32le','-').stdout,'<f4').reshape(-1,2)
print(audit.measure_loudness(KEY+'.m4a'))
print('peaks',event_peaks(audio,anchors(None,0),15))
print('mute center peak',np.abs(audio[798080:804320]).max())
