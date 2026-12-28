import json,csv,base64
from pathlib import Path
def data(f):return json.loads(Path(f).read_text())
def enc(f):return base64.b64encode(Path(f).read_bytes()).decode()
s=data('samples.json')
a=data('../replay/data.json')
s.update(videos=dict(wall=enc('allwall.mp4'),gold=enc('gold_stack.mp4')),events=data('events.json'),songs=a['songs'],peaks=a['peaks'])
shares={r['id']:r['share_display'] for r in csv.DictReader(open('public.csv'))}
for r in s['rows']:
    k=r['id']
    r['img']=enc(k+'.jpg' if k in shares else '../common/stills/'+k+'.jpg')
    if k in shares:r['share']=shares[k]
for r in s['tail']:r['img']=enc('tail'+r['id']+'.jpg')
Path('index.html').write_text(Path('page.in').read_text().replace('@@DATA@@',json.dumps(s,ensure_ascii=False).replace('</','<\\/')))
