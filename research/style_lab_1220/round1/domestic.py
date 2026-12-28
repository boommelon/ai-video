"""Re-use the previous measurement code, only for successfully sampled files."""
from pathlib import Path
import sys,json
sys.path.insert(0,'..')
from measure import measure
out=Path('domestic.json')
saved=json.loads(out.read_text()) if out.exists() else {}
for f in sorted(Path('.').glob('dy*.mp4')):
    k=f.stem
    if k in saved or not f.with_suffix('.json').exists():continue
    info=json.loads(f.with_suffix('.json').read_text())
    d=measure(k,f)
    print(k,d['dim'],d['sec'],len(d['flux']))
    if d['dim']!=[info['w'],info['h']]:continue
    saved[k]=dict(info=info,**d)
    out.write_text(json.dumps(saved))
