from pathlib import Path
import re,hashlib,zipfile,base64,json
sha=lambda b:hashlib.sha256(b).hexdigest()
out=Path('E:/Desktop/AI视频/Vibe-Lab-1221')
assert out.parent.is_dir()
def ref(m):return base64.b64encode(Path(m[1].decode()).read_bytes())
with zipfile.ZipFile('reader-win-parts.zip') as src:
    checks=json.loads(src.read('checks.json'))
    pages={}
    for name,k in checks.items():
        assert re.fullmatch(r'0[1-6]\.html|00-START\.html',name)
        pages[name]=re.sub(rb'@@media\((round[12]/[a-z_]+\.mp4)\)@@',ref,src.read(name))
        assert sha(pages[name])==k,name
    out.mkdir(exist_ok=True)
    for name,s in pages.items():
        p=out/name
        if not p.exists():p.write_bytes(s)
        assert sha(p.read_bytes())==checks[name]
print('Verified',len(pages))
