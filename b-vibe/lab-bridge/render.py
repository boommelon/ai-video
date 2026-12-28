"""Run from this directory on the render PC, e.g. python render.py movie NYD."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'_lib'))
from canvas_render import Batch, snap
from assemble import source
from sound import mix

ids=list('NRYKPVD')
names=['alpine','wide','candy','porch','step','chase','duet']
frames=[
 [.10,.57,1.36,2.50,3.07,3.72,4.44,5,6.01,7.05,7.6,7.99,8.56,9.49],
 [.10,.57,1.36,2.50,3.07,3.72,4.44,5,6.01,7.05,7.6,7.99,8.56,9.49],
 [.1,1.64,2.45,3.52,4.16,5.41,5.94,6.39,6.9,7.38,7.82,8.49,9.42,10.7]]
def marks(i):
    if i==6:return [.23,1.4,2.34,4.62,5.39,5.99,6.45,7.10,7.66,8.25,8.84,9.19,9.6,10.76]
    if i==5:return [.1,.61,1.22,1.72,1.95,2.58,3,3.9,4.54,4.93,5.6,5.99,6.56,7.53]
    return frames[i//2]

def events(page, i):
    if i == 4:
        steps = page.evaluate('stageFor(4).events') if page else json.loads(Path('../lab-1221/contacts.json').read_text())
        return [t for t, _ in steps[0][20:]]
    doc = page.evaluate('i=>stageFor(i).events', i) if page else json.loads(Path('proof/'+ids[i]+'.json').read_text())
    nodes = [node for take in ([doc['a'],doc['b']] if i==6 else [doc]) for node in take['nodes']]
    if any(n['draw'] >= n['f'] for n in nodes):
        raise ValueError('note drawn after landing')
    return [n['f']/30 for n in nodes]


def extra(page, i):
    if i != 4:
        key = 'proof/'+ids[i]
        data = page.evaluate('i=>stageFor(i).events', i)
        Path(key+'.json').write_text(json.dumps(data, indent=2))
        for j, t in enumerate([1.93,5,7.98,9.41]):
            Path(key+str(j)+'.jpg').write_bytes(snap(page,i,t))


batch = Batch(ids, names, [300,300,300,300,330,240,336], marks, [5,5,5,9.22,6.9,3,7.66],
              mix, events, source, proof_extra=extra,
              audio=lambda i: '../lab-1221/out/walk_master.mp4' if i==4 else None)
scene, movie = batch.scene, batch.movie

if __name__ == '__main__':
    batch.main()
