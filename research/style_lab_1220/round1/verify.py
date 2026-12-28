"""Cross-check the transferred preview bytes, single clock and visual differences."""
from study import *
checks=read('verify.json')
assert len(checks)==12
for k,d in checks.items():
    b=Path(k).read_bytes()
    assert b.find(b'mdat')>b.find(b'moov')>0 and len(b)==d['size']<=3000000 and hashlib.sha256(b).hexdigest()==d['sha'],k
audit={k:v for stem in ('wall','gold','meter','rule') for k,v in read(stem+'_audit.json').items()}
assert len(audit)==16
for k,r in audit.items():
    assert r['frames']==360 and r['fps']==60 and r['width']==(1080 if '_master' in k else 540) and r['height']*9==r['width']*16
    if '_master' not in k:assert r['bytes']==checks[k]['size']
for k,d in list(audit.items())+[(k,r) for k,r in checks.items() if 'audio' in r]:
    assert -15.5<=d['lufs']<=-12.5 and d['tp']<=-1 and d['audio']==audit[('gold' if k.startswith('gold') else 'wall')+'_base.mp4']['audio']
out=[]
for stem in ['wall','gold','meter','rule']:
    for size,modes in read(stem+'_diff.json').items():
        for mode,arr in modes.items():
            x=np.array(arr)
            assert x.shape==(360,3)
            out.append(dict(scene='gold' if stem=='gold' else 'wall',variant=mode,size=size.strip('_'),
                        changed_pct=round(float(x[:,1].mean()*100),4),
                        score_share_pct=round(float(100*x[:,2].sum()*60*212/(x[:,1].sum()*480*270)),3) if stem!='gold' else '',
                        peak_frame=int(x[:,1].argmax())))
table('diff.csv',out)
sim=read('../../../b-vibe/b004-dimension-breakout/comic-remotion/src/v4/simData.json')
frames=sim['frames'][450:810]
counts=[sum(row[5][b['id']]=='1' for b in sim['bricks_init'] if not b['iron']) for row in frames]
hits=[i for i in range(1,360) if counts[i]!=counts[i-1]]
assert [counts[0]]+[counts[i] for i in hits]==list(range(15,-1,-1))
assert hits[-1]==round(sim['iron_collapsed_t']*60)-450==294
assert all(abs((i+450)/60-t)<1e-4 for i,t in zip(hits,read('plan.json')['wall']['events'],strict=True))
print('All preview files verified, 8 master records checked. Rule frames',hits[4],hits[-1])
write('events.json',dict(wall=hits,gold=[round(t*60)-690 for t in read('plan.json')['gold']['events'] if 690<=t*60<1050]))
