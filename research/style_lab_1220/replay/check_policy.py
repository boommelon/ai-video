"""Apply three-frame proposal to layouts not used to choose music policies."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bind import schedule
from replay.experiment import simulate,events
data=json.loads((HERE/'data.json').read_text())
rows=json.loads((HERE/'transfer.json').read_text())['unseen_rows']
out={}
for key in data['peaks']:
    out[key]=[dict(policy=p,tests=0,within3=0,matched=0,onsets=0) for p in ['base','max_count','finish_0f','finish_3f']]
for row in rows:
    sim=simulate(row['pull'],row['step'],row['shift'])
    hits,c=events(sim)
    assert c==row['collapse'] and len(hits)==row['hits']
    if c is None: continue
    unique=sorted(set(hits))
    for key,peaks in data['peaks'].items():
        for stat,v in zip(out[key],schedule(unique,c,peaks)):
            stat['tests']+=1
            stat['within3']+=int(v['gap']<=3)
            stat['matched']+=v['matches']
            stat['onsets']+=len(unique)
out['all']=[dict(policy=group[0]['policy'],**{k:sum(s[k] for s in group) for k in ('tests','within3','matched','onsets')}) for group in zip(*out.values())]
print(out)
(HERE/'policy.json').write_text(json.dumps(out,indent=2)+'\n')
