"""Perturb layout, fit on original only, then measure transfer. All times in 60 fps frames."""
import json, statistics as st, random, itertools
from experiment import HERE, MUSIC, START, BASE, FIXED, PULLS, STEPS, SONGS, simulate, events, matched, rank, transients, OFFSETS

def describe(xs):
    return {'n':len(xs),'min':min(xs),'median':st.median(xs),'max':max(xs)}

def main():
    data=json.loads((HERE/'data.json').read_text())
    peaks=data['peaks']
    ref=next(r for r in data['runs'] if r['shift']==0 and r['pull']==.22 and r['step']==42)
    assert ref['c']==FIXED
    controls={}
    # Same interval multiset, first and last hit. Read after the same 61-way search.
    rng=random.Random(1220)
    gaps=[b-a for a,b in zip(ref['hits'],ref['hits'][1:])]
    shuffled=[]
    for _ in range(500):
        rng.shuffle(gaps)
        shuffled.append(list(itertools.accumulate(gaps,initial=ref['hits'][0])))
    for k in SONGS:
        hits=ref['hits']
        orig=rank(hits,peaks[k])
        assert orig==ref['m'][k]
        scores=[rank(h,peaks[k])['best'] for h in shuffled]
        choices=[i for i in OFFSETS if len(matched(hits,peaks[k],i,3))==orig['best']]
        flac=transients(next(MUSIC.glob(k+'_*.flac')))
        controls[k]=dict(mp3=orig,tied_offsets=choices,flac=rank(hits,flac),
             flac_at_mp3_choice=len(matched(hits,flac,orig['offset'],3)),
             shuffled_best=describe(scores),shuffled_ge=sum(s>=orig['best'] for s in scores),
             final_pop_is_matched_at_choice=hits[-1] in [a for a,b in matched(hits,peaks[k],orig['offset'],3)])
    # Fit a presentation constraint on the original layout. No musical score used.
    fit=[r for r in data['runs'] if r['shift']==0 and r['c'] is not None]
    best=min(fit,key=lambda r:(abs(r['c']-FIXED),r['pull'],r['step']))
    rows=[]
    for shift,p,s in itertools.product([-24,24,72],PULLS,STEPS):
        hits,c=events(simulate(p,s,shift))
        rows.append(dict(shift=shift,pull=p,step=s,hits=len(hits),collapse=c))
    chosen=[r for r in rows if r['pull']==best['pull'] and r['step']==best['step']]
    family={}
    for p in PULLS:
        cs=[r['collapse'] for r in rows if r['pull']==p and r['collapse'] is not None]
        family[p]=describe(cs) if cs else dict(n=0)
    # Check whether one globally stored music offset generalizes even with a fixed song.
    compare={}
    for k in SONGS:
        fixed=ref['m'][k]['offset']
        pairs=[(r['m'][k]['base'],len(matched(r['hits'],peaks[k],fixed,3)),r['m'][k]['best'])
               for r in data['runs'] if r['shift']==48 and r['c'] is not None]
        compare[k]=dict(n=len(pairs),better=sum(b>a for a,b,c in pairs),worse=sum(b<a for a,b,c in pairs),
            equal=sum(b==a for a,b,c in pairs),totals=list(map(sum,zip(*pairs))))
    report=dict(controls=controls,mp3_offset_on_shift48=compare,fitted=[best['pull'],best['step']],
        unseen_chosen=chosen,unseen_by_pull=family,unseen_rows=rows)
    (HERE/'transfer.json').write_text(json.dumps(report,indent=2)+'\n')
    del report['unseen_rows']
    print(json.dumps(report,indent=1))
if __name__=='__main__': main()
