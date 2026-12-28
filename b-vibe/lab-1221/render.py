"""Run from this directory on the render PC, e.g. python render.py movie M."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'_lib'))
from canvas_render import Batch, snap  # snap is used by the existing review scripts
from sound import mix

ids=['M','K','T','N','P','H']
names=['walk','wait','booth','still','tide','open']
frames=[[0,.42,1.22,2.58,3.52,4.17,5.2,5.98,6.36,6.93,7.4,7.95,9.03,10.65],
        [0,.7,1.26,1.8,2.1,2.5,2.9,3.38,3.86,4.32,4.94,5.42,5.9,6.82],
        [0,.45,1,1.55,2.18,2.7,3.2,3.67,4.1,4.66,5.12,5.68,6.46,7.72]]

def events(page, i):
    if i < 2:
        steps = page.evaluate('contact') if page else json.loads(Path('contacts.json').read_text())
        return [t for t, _ in steps[0][23 if i else 20:]]
    return [4.133, 4.224, 4.46] if i < 4 else []

counts = [330, 330, 210, 210, 240, 240]
covers = [7.44, 7.44, 5.42, 5.42, 5.08, 5.08]

def source():
    return Path('draw.js').read_text(encoding='utf8')+'\nfunction frameAt(i,t){[street,booth,tide][i>>1](t,i%2)}'

batch = Batch(ids, names, counts, lambda i: frames[i//2], covers, mix, events, source, budget=19500)
scene, movie = batch.scene, batch.movie

if __name__ == '__main__':
    batch.main()
