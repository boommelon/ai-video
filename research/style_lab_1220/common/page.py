import csv,base64,json
from pathlib import Path
P=Path(__file__).parent
def read(name):return json.loads((P/(name+'.json')).read_text())
rows=[]
meta={m['id']:m for m in read('sources')}
trim=read('sensitivity')
for r in csv.DictReader((P/'features.csv').open(encoding='utf-8-sig')):
    k=r['id']
    r.update(img=base64.b64encode((P/'stills'/(k+'.jpg')).read_bytes()).decode(),trim=trim.get(k),media=meta[k]['media'])
    rows.append(r)
gaps=[b-a for run in read('../replay/data')['runs'] for a,b in zip(sorted(set(run['hits'])),sorted(set(run['hits']))[1:])]
assert len(gaps)==read('decay')['variants']['gaps']
s=(P/'page.in').read_text().replace('@@DATA@@',json.dumps(dict(rows=rows,hits=read('decay')['hits'],gaps=gaps),ensure_ascii=False))
(P/'index.html').write_text(s)
