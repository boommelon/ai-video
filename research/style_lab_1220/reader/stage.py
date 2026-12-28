"""Send only new content. The Windows staging area already holds the test MP4s."""
from pathlib import Path
import re,hashlib,zipfile,base64,json
here=Path(__file__).resolve().parent
lab=here.parent
sha=lambda b:hashlib.sha256(b).hexdigest()
names={sha(base64.b64encode(p.read_bytes())):d+'/'+p.name for d in ['round1','round2'] for p in (lab/d).glob('*.mp4')}
names[sha(base64.b64encode((lab.parents[1]/'b-vibe/b007-last-note/out/coda.mp4').read_bytes()))]='round2/coda.mp4'
def ref(m):
    if len(m.group())<1100000:return m.group()
    k=names[sha(m.group())]
    return ('@@media('+k+')@@').encode()
with zipfile.ZipFile(here/'Vibe-Lab.zip') as src,zipfile.ZipFile(here/'win-parts.zip','w',compression=zipfile.ZIP_DEFLATED) as dest:
    checks={}
    for name in src.namelist():
        s=src.read(name)
        checks[name]=sha(s)
        if name in ('02.html','03.html'):s=re.sub(rb'[a-zA-Z0-9+/]{100,}={0,2}',ref,s)
        dest.writestr(name,s)
    dest.writestr('checks.json',json.dumps(checks))
