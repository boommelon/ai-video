"""b004 v4: replay an old simulation without calling its file writer."""
from pathlib import Path
import json, itertools, hashlib, subprocess, shutil, statistics, csv, base64
import numpy as np
from scipy.signal import find_peaks

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]/'b-vibe/b004-dimension-breakout'
SOURCE=ROOT/'scripts/sim_v4_breakout.py'
ORIGINAL=ROOT/'comic-remotion/src/v4/simData.json'
MUSIC=ROOT/'audio/comic_bgm'
FPS=60
START=432
END=936
def simulate(pull,step,shift=0):
    # Only execute the numerical prefix of the local, trusted project simulation.
    code,sep,_=SOURCE.read_text().partition('    out = Path(')
    assert sep and code.count('pull = 0.22')==1 and code.count('soft_broken * 42.0')==1
    code=code.replace('pull = 0.22', f'pull = {pull!r}').replace('soft_broken * 42.0',f'soft_broken * {step!r}')
    assert code.count("WALL_LEFT = 28.0")==1
    code=code.replace("WALL_LEFT = 28.0", f"WALL_LEFT = {28.0+shift!r}")
    ns={}
    exec(compile(code+'    return summary\n',str(SOURCE), 'exec'),ns)
    return ns['run_sim']()

def events(sim):
    hits=[round(e['t']*FPS) for e in sim['events'] if e['type']=='brick_pop']
    collapse=sim['iron_collapsed_t']
    return hits, round(collapse*FPS) if collapse is not None else None
PULLS=[0,.04,.08,.12,.16,.22,.28,.35]
STEPS=[0,20,42,60,80]
SONGS=['c1','c2','c3']
BASE=498  # 8.30s, original music in point at launch
FIXED=744  # 12.40s hardcoded caption and sub-boom
OFFSETS=range(-30,31)
def transients(path):
    """Spectral flux, 10ms hop. This does not estimate beats, downbeats or drops."""
    pcm=subprocess.check_output([shutil.which('ffmpeg') or 'ffmpeg','-v','error','-threads','1',
        '-i',str(path),'-ac','1','-ar','16000','-f','f32le','-'])
    x=np.frombuffer(pcm,dtype='<f4')
    frames=np.lib.stride_tricks.sliding_window_view(x,640)[::160]
    spec=np.abs(np.fft.rfft(frames*np.hanning(640),axis=1))
    flux=np.maximum(0,np.diff(spec,axis=0)).sum(axis=1)
    idx=find_peaks(flux,distance=12,height=np.percentile(flux,90))[0]
    return [round((int(i)+3)*FPS/100) for i in idx]

def matched(hits,peaks,offset,tol):
    # earliest feasible partner, sorted, 1:1 for a common symmetric tolerance
    i=0
    pairs=[]
    for h in hits:
        t=h-START+BASE+offset
        while i<len(peaks) and peaks[i]<t-tol:
            i+=1
        if i<len(peaks) and peaks[i]<=t+tol:
            pairs.append([h,peaks[i]])
            i+=1
    return pairs

def rank(hits,peaks):
    counts={k:len(matched(hits,peaks,k,3)) for k in OFFSETS}
    k=max(OFFSETS,key=lambda x:(counts[x],-abs(x),-x))
    return {'base':counts[0],'offset':k,'best':counts[k],
        'median':statistics.median(counts.values()),
        'tight':len(matched(hits,peaks,k,1)),'loose':len(matched(hits,peaks,k,5))}

def main():
    original=json.loads(ORIGINAL.read_text())
    assert simulate(.22,42)==original and original['fps']==FPS
    peaks={key:transients(MUSIC/(key+'.mp3')) for key in SONGS}
    rows=[]
    traces=[]
    for shift,p,s in itertools.product([0,48],PULLS,STEPS):
        sim=simulate(p,s,shift)
        hits,c=events(sim)
        assert len(hits)==sim['soft_broken'] and all(START<=i<END for i in hits)
        assert len(set(e['bid'] for e in sim['events'] if e['type']=='brick_pop'))==len(hits)
        assert c is None or (len(hits)==15 and c>=max(hits))
        music={key:rank(hits,peaks[key]) for key in SONGS}
        row=dict(shift=shift,pull=p,step=s,hits=len(hits),collapse_frame=c,
                 old_caption_minus_event_frames=FIXED-c if c else None,
                 gaps_under_6f=sum(b-a<6 for a,b in zip(hits,hits[1:])))
        for key,r in music.items():
            row.update({key+'_'+a:b for a,b in r.items()})
        rows.append(row)
        traces.append(dict(shift=shift,pull=p,step=s,hits=hits,c=c,m=music,
            events=[[round(e['t']*FPS),e['bid']] for e in sim['events'] if e['type']=='brick_pop'],
            xy=[[round(x),round(y)] for x,y,*_ in sim['frames'][START:END]]))
    with (HERE/'grid.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary={}
    for shift in [0,48]:
        subset=[r for r in rows if r['shift']==shift]
        ok=[r for r in subset if r['collapse_frame'] is not None]
        summary[str(shift)]=dict(n=len(subset),cleared=len(ok),
            within_one=sum(abs(r['old_caption_minus_event_frames'])<=1 for r in ok),
            within_three=sum(abs(r['old_caption_minus_event_frames'])<=3 for r in ok),
            earliest=min(r['collapse_frame'] for r in ok),latest=max(r['collapse_frame'] for r in ok),
            by_pull={str(p):sum(r['pull']==p for r in ok) for p in PULLS})
    for key in SONGS:
        r=next(t for t in traces if not t['shift'] and t['pull']==.22 and t['step']==42)
        summary[key]=dict(r['m'][key],reusing_c1=len(matched(r['hits'],peaks[key],r['m']['c1']['offset'],3)))
    summary['sha256']={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [SOURCE,ORIGINAL]+[MUSIC/(i+'.mp3') for i in SONGS]}
    (HERE/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    data=dict(start=START,end=END,base=BASE,fixed=FIXED,fps=FPS,peaks=peaks,
        pulls=PULLS,steps=STEPS,runs=traces,
        bricks=[[b['x'],b['y']] for b in original['bricks_init']],
        songs={k:base64.b64encode((MUSIC/(k+'.mp3')).read_bytes()).decode() for k in SONGS})
    (HERE/'data.json').write_text(json.dumps(data,separators=(',',':')))
    print(json.dumps(summary,indent=2))
if __name__=='__main__':
    main()
