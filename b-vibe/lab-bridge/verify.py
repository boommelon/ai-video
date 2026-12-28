import json
from pathlib import Path
import sys
from render import batch

if __name__ == '__main__':
    tracks = batch.recheck(sys.argv[1:], [('alpine', 'wide', 'candy')])
    if 'step' in tracks:
        walk = json.loads(Path('../lab-1221/out/walk_audit.json').read_text())
        if tracks['step'] != walk['out/walk.mp4']['audio']:
            raise ValueError('street audio changed')
