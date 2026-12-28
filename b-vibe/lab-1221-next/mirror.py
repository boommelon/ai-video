import zipfile,hashlib,json
from pathlib import Path
members=['00-START.html','口袋实验.html','听一次再弹.html','闭眼听两遍.html']
for k in ['learn','sit','chime','miss','hold','pop']:
    if k in ['learn','chime','hold']:members.append('out/'+k+'_start.jpg')
    members.extend(['out/'+k+'.mp4','out/'+k+'.jpg'])
with zipfile.ZipFile('Vibe-08-15.zip','w',zipfile.ZIP_STORED) as z:
    for k in members:z.write(k)
with zipfile.ZipFile('Vibe-08-15.zip') as z:
    assert z.testzip() is None
    print('Mirror',len(z.namelist()),hashlib.sha256(b''.join(z.read(k) for k in sorted(z.namelist()))).hexdigest(),flush=True)
