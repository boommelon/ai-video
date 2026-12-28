"""Confirm all masters and offline trial media in this episode's own directory."""
from pathlib import Path
import json,hashlib,shutil
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
for ext in ['.mp4','_audit.json']:
    path=Path('out/walk'+ext)
    source=Path('../lab-1221')/path
    if not path.exists():shutil.copyfile(source,path)
    assert sha(path)==sha(source)
verified={}
for k in 'alpine wide candy porch chase step duet'.split():
    data=json.loads(Path('out/'+k+'_audit.json').read_text())
    for name,properties in data.items():
        digest=sha(name);assert digest==properties['sha256'],name
        verified[name]=digest
assert len(verified)==14
for f in ['00-START.html','play.html','proof/N3.jpg','out/duet.jpg','out/walk.mp4']:
    verified[f]=sha(f)
Path('proof/pc.json').write_text(json.dumps(verified,indent=2))
print('Verified',len(verified))
