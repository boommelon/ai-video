import sys,json
from pathlib import Path
sys.path[:0]=['../round1','../common']
from study import read,describe,table,write
import numpy as np
prior=read('../common/traces.json')|read('../round1/domestic.json')
seen={d['sha256'] for d in prior.values()}
added=read('additional.json')
filtered={}
for k,v in added.items():
    s=v['sha256']
    if s not in seen and k not in prior: filtered[k]=v
    seen.add(s)
print(len(added),len(filtered))
rows=[]
for k,d in filtered.items():
    source='抖音' if k.startswith('dy') else '小红书'
    ref='https://www.douyin.com/video/'+k[2:] if k.startswith('dy') else 'https://www.xiaohongshu.com/explore/'+k[3:]
    rows.append(dict(key=k,source=source,**describe(k,d),sha256=d['sha256'],ref=ref))
table('extra.csv',rows)
def info(group):
    v=[r for r in group if r['height']>r['width']]
    a=[r for r in group if 'rho' in r]
    def median(f):return round(float(np.median([r[f] for r in a])),4)
    return dict(total=len(group),portrait=len(v),audio=len(a),rho=median('rho'),ties0=sum(r['ties']==0 for r in a),ties37plus=sum(r['ties']>=37 for r in a),rank_motion_vs_diff=round(float(__import__('scipy').stats.spearmanr([r['motion'] for r in a],[r['diff'] for r in a]).statistic),3))
sets={'initial':[describe(k,d) for k,d in prior.items()],'extra':rows,'dy':[r for r in rows if r['key'].startswith('dy')],'xhs':[r for r in rows if r['key'].startswith('xhs')]}
sets['all']=sets['initial']+rows
summary={k:info(g) for k,g in sets.items()}
print(summary)
write('summary.json',summary)
if Path('proof.json').exists():
    tests=[dict(key=k,**describe(k,d)) for k,d in read('proof.json').items()]
    table('controlled.csv',tests)
    print(tests)
