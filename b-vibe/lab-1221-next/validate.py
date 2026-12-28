from pathlib import Path
import hashlib,json,zipfile
files=[]
for k in ['learn','sit','chime','miss','hold','pop']:
    for file,row in json.loads(Path(f'out/{k}_audit.json').read_text()).items():
        data=Path(file).read_bytes()
        assert row['sha256']==hashlib.sha256(data).hexdigest()
        assert 0<data.index(b'moov')<data.index(b'mdat')
        files.append(file)
print('verified',len(files),flush=True)
with zipfile.ZipFile('finalcheck.zip','w') as z:
    for f in ['00-START.html','口袋实验.html','听一次再弹.html','proof/rhythm.jpg','proof/relay.json','proof/trials.json','proof/tune.jpg','proof/studio.jpg','proof/cups.jpg','proof/fingers.jpg']:
        if Path(f).exists():z.write(f)
