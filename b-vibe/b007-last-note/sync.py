"""Run in Windows staging/edition once final video and delivery files are verified."""
from pathlib import Path as P
import hashlib,json,shutil
out=P('E:/Desktop/AI视频/B线-抖音Vibe/b007-last-note')
assert out.parent.is_dir()
assert all(hashlib.sha256(P(f).read_bytes()).hexdigest()==m['sha256'] for f,m in json.load(open('coda_audit.json')).items())
for f in ('coda.mp4','coda_master.mp4','coda.mp3','sheet.jpg','cover.jpg','coda_audit.json','delivery.json','atelier.py','clockwork.py','finish.py','mux.py','chime.py','still.py','play.html','coda.json','动态脚本.md'):
    src=P(f)
    target=out/('final' if f.endswith(('.mp4','.jpg','.mp3')) or f in ('delivery.json','coda_audit.json') else '')/f
    target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():shutil.copy2(src,target)
    assert hashlib.sha256(src.read_bytes()).digest()==hashlib.sha256(target.read_bytes()).digest()
print('all copies verified')
