"""Audit on exported animation data. All units are world units, +X toward palm."""
import json,sys,math
from pathlib import Path
p=Path(sys.argv[1])
d=json.loads(p.read_text())
assert [i['f'] for i in d]==list(range(192))
print('Frame   local tip XYZ   screen (%)')
for f in range(101,126):
 x=d[f]
 print(f,[round(a,3) for a in x['local']],[round(a,2) for a in [(1+x['screen'][0])*50,(1-x['screen'][1])*50]])
print('Max gap on 108-122',max(math.dist(i['local'],(0,0,0)) for i in d[108:123]))
assert all(math.dist(i['local'],(0,0,0))<.0001 for i in d[108:123])
