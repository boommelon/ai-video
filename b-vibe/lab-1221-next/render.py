"""Run from this directory on the render PC, e.g. python render.py movie G."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'_lib'))
from canvas_render import Batch, snap  # snap is used by the existing review scripts
from sound import mix

ids=list("QZGXJF")
names=['learn','sit','chime','miss','hold','pop']
frames=[
 [0,.8,1.8,2.4,2.97,3.45,4.0,4.78,5.15,5.49,5.91,6.16,6.76,7.77],
 [.1,.6,1.15,1.51,1.84,2.41,3.42,4.35,4.92,5.92,6.54,7.12,7.31,8.06],
 [.1,.9,1.92,2.54,3.02,3.73,4.33,4.76,5.02,5.27,5.57,6.16,6.88,7.6]]

def events(page, i):
    if i < 2:
        return [4.133, 4.224, 4.46, 7.3, 7.39]
    if i < 4:
        if page:
            return [ev['t'] for ev in page.evaluate('a=>hits(a)', i%2)]
        # Old exports predate the event log. Recheck the original five checkpoints.
        audit = Path('out/'+names[i]+'_audit.json')
        if audit.is_file():
            row = json.loads(audit.read_text())['out/'+names[i]+'.mp4']
            if row.get('peaks'):
                return [p['time'] for p in row['peaks']]
        return [40/30,70/30,6.5,215/30,7.9] if i==2 else [40/30,70/30,6.5,7.3,241/30]
    return [149/30,149/30+1.12,149/30+1.39] if i==5 else []

counts = [240, 240, 270, 270, 240, 240]
covers = [7.12, 7.12, 5.3, 5.3, 4.73, 5.27]

def source():
    return Path('draw.js').read_text(encoding='utf8')+'\nfunction frameAt(i,t){[booth,rain,transfer][i>>1](t,i%2)}'

batch = Batch(ids, names, counts, lambda i: frames[i//2], covers, mix, events, source, budget=19500)
scene, movie = batch.scene, batch.movie

if __name__ == '__main__':
    batch.main()
