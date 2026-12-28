"""Compute diagnostics from the measured windows. python analyze.py"""
from pathlib import Path
import json,csv,math,statistics
import numpy as np
from scipy.stats import rankdata
HERE=Path(__file__).resolve().parent
def read(p):return json.loads((HERE/p).read_text(encoding='utf8'))
def alignment(v,a):
    # Ignore boundaries on the same fixed picture interval for all sound delays.
    n=min(len(v),len(a))
    if n<120 or len(set(a))<3:return {}
    x=rankdata(v[49:n-49])
    x-=x.mean()
    y=np.array([rankdata(a[49+i:n-49+i]) for i in range(-49,50)])
    y-=y.mean(axis=1,keepdims=True)
    denom=np.linalg.norm(x)*np.linalg.norm(y,axis=1)
    if min(denom)==0:return {}
    r=(y@x)/denom
    test=np.maximum.reduce([r[2:],r[1:-1],r[:-2]])
    null=np.r_[test[:37],test[60:]]
    assert len(null)==74
    return dict(rho=round(test[48],4),diff=round(test[48]-np.median(null),4),
                ties=int(sum(null>=test[48])),lag=int(np.argmax(r))-49)
def decay():
    # Exponential step response, measured relative to new target.
    rows=[]
    for fps in [24,30,60,120]:
        k=1-0.95**(60/fps)
        rows.append(dict(fps=fps,old_ms=round(1000*math.log(.5)/math.log(.95)/fps,2),k=round(k,8),
                         old_half_sec=round(.95**(fps//2),6),fixed_half_sec=round((1-k)**(fps//2),6)))
    assert len(set(r['fixed_half_sec'] for r in rows))==1
    js=read('../../../b-vibe/b004-dimension-breakout/comic-remotion/src/v4/simData.json')
    hits=[e['t'] for e in js['events'] if e['type']=='brick_pop']
    runs=read('../replay/data.json')['runs']
    def summary(seqs):
        gaps=[b-a for s in seqs for a,b in zip(s,s[1:]) if b>a]
        return dict(sequences=len(seqs),gaps=len(gaps),shortest_ms=round(1000*min(gaps),2),
                    curves=[dict(half_ms=round(t,3),over_half=sum(g+1e-9<t/1000 for g in gaps),
                                 max_residual=round(2**(-1000*min(gaps)/t),4)) for t in [30,math.log(2)*1000/12,100,1000*math.log(.5)/math.log(.95)/60]])
    return dict(scanning=rows,hits=hits,original=summary([hits]),variants=summary([[h/60 for h in sorted(set(r['hits']))] for r in runs]))
def main():
    raw=read('traces.json')
    out=[]
    for meta in read('sources.json'):
        k=meta['id']
        if k not in raw:continue
        d=raw[k]
        m=d['motion']
        a=d['flux']
        assert len(m)==round(d['sec']*24)-1 and 0<=d['area']<=1 and 0<=d['net']<=1.0001
        out.append(dict(id=k,group=meta['group'],title=meta['title'],sec=d['sec'],width=d['dim'][0],height=d['dim'][1],
                    area=round(d['area'],5),net=round(d['net'],5),peak_s=round(d['peak']/24,3),
                    max_share=round(max(m)/sum(m),6),head_share=round(sum(m[:24])/sum(m),6),mean_motion=round(statistics.mean(m),6),flux_n=len(a),ref=meta['ref'],**alignment(m,a)))
    keys=list(dict.fromkeys(k for r in out for k in r))
    with (HERE/'features.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(out)
    results=decay()
    (HERE/'decay.json').write_text(json.dumps(results,indent=2))
    print(len(out),len(set(d['sha256'] for d in raw.values())),sum('rho'in r for r in out))
    print(results)
    for r in out:print(*[r.get(x,'') for x in 'id area net peak_s rho diff ties lag'.split()])
if __name__=='__main__':main()
