from pathlib import Path as P
import sys,json
sys.path.insert(0,'..')
from measure import measure
out=P('additional.json')
a=json.loads(out.read_text()) if out.exists() else {}
for folder in ['library-dy','dy_ref','xhs_mp4']:
 for p in sorted(P('../../'+folder).rglob('*.mp4')):
    k=('xhs' if folder=='xhs_mp4' else 'dy')+p.stem.replace('dy_','')
    if k in a: continue
    try: a[k]=dict(source=folder,**measure(k,p))
    except Exception as e:print(k,type(e).__name__);continue
    out.write_text(json.dumps(a))
    print(len(a),k,flush=True)
