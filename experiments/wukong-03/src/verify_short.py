import pathlib,hashlib,json
from pathlib import Path
files={}
for p in [Path('out/short_master.mp4'),Path('out/short_preview.mp4'),Path('proof/short_final.mp3'),Path('proof/short_final_sheet.jpg'),Path('proof/short_impact_zoom.jpg'),Path('proof/s4.jpg')]:
 b=p.read_bytes()
 files[p.as_posix()]={'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
 if p.suffix=='.mp4':
  assert 0<b.index(b'moov')<b.index(b'mdat')
  files[p.as_posix()]['faststart']=True
 if p.name=='short_master.mp4':
  for j in range(4):Path('piece'+str(j)).write_bytes(b[len(b)*j//4:len(b)*(j+1)//4])
Path('proof/short_files.json').write_text(json.dumps(files,indent=2))
