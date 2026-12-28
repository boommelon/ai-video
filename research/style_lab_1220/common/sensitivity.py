"""Window sensitivity of the same UI recordings after dropping the first second."""
from measure import read,Path,json,FPS,np
rows={}
for r in json.load(open('sources.json',encoding='utf8')):
    k=r['id']
    if not k.startswith('C'):continue
    rgb=read(Path(r['path']))[0][FPS:].astype('int16')
    d=np.abs(np.diff(rgb,axis=0)).mean(axis=3,dtype='f')/255
    m=d.mean((1,2))
    area=m**2/np.maximum((d*d).mean((1,2)),1e-10)
    step=3
    ds=np.abs(rgb[step:]-rgb[:-step]).mean((1,2,3))
    den=sum(ds[j:j+len(rgb)-FPS] for j in range(0,FPS,step))
    rows[k]=dict(area=float(np.average(area,weights=m)),net=float(np.abs(rgb[FPS:]-rgb[:-FPS]).mean((1,2,3)).sum()/den.sum()))
    print(k,flush=True)
Path('sensitivity.json').write_text(json.dumps(rows,indent=2))
