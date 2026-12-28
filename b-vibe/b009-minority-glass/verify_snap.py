"""Use the project's onset-aware, frame-quantized snap on both exported audio streams."""
import sys,json
from pathlib import Path
sys.path.insert(0,'../../_lib' if Path('../../_lib').is_dir() else 'base')
if sys.platform=='win32':
    import os
    from imageio_ffmpeg import get_ffmpeg_exe
    os.environ.setdefault('FFMPEG',get_ffmpeg_exe())
from audio_anatomy import analyze_audio,snap_cuts_to_drops
events=json.loads(Path('proof/events.json').read_text())
frames=[0]+events['hits']+[630]
for ext,name in [('mp4','impact'),('mp3','mp3')]:
    path='out/minority.'+ext
    analysis,_,_=analyze_audio(path,hop_s=.005,max_drops=None)
    result=snap_cuts_to_drops(analysis,[(t-s)/30 for s,t in zip(frames,frames[1:])],render_fps=30,tolerance_s=.015)
    result.update(source=path,hop_ms=5,frames=[round(t*30) for t in result['boundaries_s']])
    assert result['frames']==frames and all(c['snapped'] for c in result['cuts'])
    Path('proof/'+name+'_snap.json').write_text(json.dumps(result,indent=2))
    print(result['cuts'])
