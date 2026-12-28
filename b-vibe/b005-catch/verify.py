"""Read back the two encodes, compare each cut to the pre-foley waveform."""
import cv2
import json
import numpy as np
from pathlib import Path
from audio_anatomy import analyze_audio
from motion import bounds,FPS,N

def check(path):
    media=cv2.VideoCapture(path)
    assert media.isOpened() and abs(media.get(cv2.CAP_PROP_FPS)-FPS)<1e-5
    previous=None
    steps=[]
    for f in range(N):
        ok,frame=media.read()
        assert ok
        stamp=media.get(cv2.CAP_PROP_POS_MSEC)
        assert abs(stamp-f/FPS*1000)<1, (f,stamp)
        small=cv2.resize(frame,(180,320),interpolation=cv2.INTER_AREA)
        steps.append(round(float(np.mean(cv2.absdiff(previous,small))),4) if f else 0.)
        previous=small
    assert not media.read()[0]
    media.release()
    audio,_,_=analyze_audio(path,max_drops=None)
    dry=json.loads(Path('score.wav.json').read_text('utf8'))['onsets_s']
    cuts=[]
    for b in bounds[1:-1]:
        event=max(range(b-3,b+4),key=steps.__getitem__)
        onset=min(audio['onsets_s'],key=lambda x:abs(x-b/FPS))
        prior=min(dry,key=lambda x:abs(x-b/FPS))
        cuts.append(dict(frame=b,local_max_frame=event,adjacent_mad=steps[b],dry_onset=prior,
                         encoded_onset=onset,picture_minus_audio_ms=round((event/FPS-onset)*1000,3)))
    return dict(frames=N,fps=FPS,cuts=cuts,dead_air=audio['dead_air_spans'],
                rms20ms_onsets=audio['onsets_s'],frame_mean_differences=steps)

if __name__=='__main__':
    data={path:check(path) for path in ('master.mp4','preview.mp4')}
    Path('alignment.json').write_text(json.dumps(data,indent=2),'utf8')
    for report in data.values():
        print(report['cuts'])
        for cut in report['cuts']:
            assert cut['frame']==cut['local_max_frame']
            assert abs(cut['picture_minus_audio_ms'])<=1000/FPS
