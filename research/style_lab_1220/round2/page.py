import json,base64,hashlib
from pathlib import Path as P
song=P('../../../b-vibe/b007-last-note/out')
media={}
for k in ['coda','linear','together','plain','ball','crack','pause']:
    p=song if k=='coda' else P('.')
    checks=json.loads((p/(k+'_audit.json')).read_text())
    name=k+'.mp4'
    b=(p/name).read_bytes()
    assert hashlib.sha256(b).hexdigest()==checks[name]['sha256']
    media[k]='data:video/mp4;base64,'+base64.b64encode(b).decode()
s=P('page.in').read_text()
P('index.html').write_text(s.replace('MEDIA',json.dumps(media)).replace('SAMPLE',P('summary.json').read_text()))
