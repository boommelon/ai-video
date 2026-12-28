"""Derive cross-source diagnostics locally from saved measurements. No video decoding."""
from pathlib import Path
import csv,sys,json,hashlib
import numpy as np
from scipy.stats import rankdata
from scipy.cluster.hierarchy import linkage,cut_tree
from sklearn.metrics import silhouette_score,adjusted_rand_score
sys.path.insert(0,'../common')
from analyze import alignment
def read(f):return json.loads(Path(f).read_text())
def write(f,d):Path(f).write_text(json.dumps(d,ensure_ascii=False,indent=1,allow_nan=False))
def table(f,rows):
    with open(f,'w',encoding='utf-8-sig',newline='') as w:
        c=csv.DictWriter(w,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        c.writeheader();c.writerows(rows)
def describe(k,d):
    m=np.array(d['motion'])
    assert abs(len(m)+1-24*d['sec'])<.02
    # Effective fraction of adjacent-frame changes that carry the motion.
    duty=m.mean()**2/(m*m).mean()
    return dict(sec=d['sec'],start=round(d.get('start',0),3),width=d['dim'][0],height=d['dim'][1],
                area=round(d['area'],5),net=round(d['net'],5),motion=round(float(m.mean()),7),
                duty=round(float(duty),5),peak_share=round(float(m.max()/m.sum()),5),
                **alignment(m,d['flux']))
def stats():
    raw=read('../common/traces.json')
    meta={r['id']:r for r in read('../common/sources.json') if r['id'] in raw}
    dom=read('domestic.json')
    titles={'dy7643352316838257216':'手势水纹','dy7669654274721775066':'波纹桌面','dy7670949515327296704':'一杯水变乐器','dy7656344198795653795':'手势控制播放器'}
    for k,d in dom.items():meta[k]=dict(group='抖音实录',title=titles[k],ref='https://www.douyin.com'+d['info']['url'])
    raw.update(dom)
    assert len({d['sha256'] for d in raw.values()})==len(raw)
    rows=[dict(id=k,group=r['group'],title=r['title'],**describe(k,raw[k]),ref=r['ref']) for k,r in meta.items()]
    tail=[dict(id=k,title=titles[k],**describe(k,d)) for k,d in read('tails.json').items()]
    table('tail.csv',tail)
    alt=read('../common/sensitivity.json')
    def matrix(rows,trim=False):
        data=[]
        for r in rows:
            k=r['id']
            if trim and k in alt:
                m=np.array(raw[k]['motion'][24:])
                r=dict(alt[k],motion=m.mean(),duty=m.mean()**2/(m*m).mean())
            data.append([r[f] for f in ['area','net','motion','duty']])
        return rankdata(data,axis=0)/len(data)
    def group(x,n):return cut_tree(linkage(x,method='ward'),n_clusters=n).ravel()
    x=matrix(rows); y=matrix(rows,True)
    def sweep(n):
        label=group(x,n)
        loo={}
        for g in sorted(set(r['group'] for r in rows)):
            mask=np.array([r['group']!=g for r in rows])
            z=matrix([r for r,b in zip(rows,mask) if b])
            loo[g]=round(float(adjusted_rand_score(label[mask],group(z,n))),3)
        return dict(k=n,silhouette=round(float(silhouette_score(x,label)),3),
                    trim_ari=round(float(adjusted_rand_score(label,group(y,n))),3),omit_group_ari=loo)
    runs=[sweep(n) for n in range(2,7)]
    best=max(runs,key=lambda t:t['silhouette'])['k']
    lab=group(x,best)
    for r,i in zip(rows,lab):r['cluster']=int(i+1)
    table('features.csv',rows)
    clusters=[]
    for i in range(1,best+1):
        group_rows=[r for r in rows if r['cluster']==i]
        med={f:round(float(np.median([r[f] for r in group_rows])),5) for f in ['area','net','motion','duty']}
        clusters.append(dict(id=i,n=len(group_rows),members=[r['id'] for r in group_rows],**med))
    report=dict(n=len(rows),sound=sum('rho' in r for r in rows),runs=runs,clusters=clusters)
    write('groups.json',report)
    print(report)
    for r in rows[-4:]+tail:print(r)
    write('samples.json',dict(rows=rows,tail=tail))
if __name__=='__main__':stats()
