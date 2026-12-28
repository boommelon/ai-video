"""Compute one unitless animation channel from event seconds or a target signal."""
import math
def follow(value, target, elapsed_s, half_ms):
    """Approach a piecewise constant target, independent of update frequency."""
    if half_ms<=0 or elapsed_s<0: raise ValueError('time')
    return target+(value-target)*2**(-1000*elapsed_s/half_ms)

def pulse_track(events_s,half_ms,fps,duration_s,cutoff_s=None):
    """Retrigger on each event. Sample the last event at or before the frame."""
    if min(fps,half_ms,duration_s)<=0:raise ValueError('invalid timing')
    ts=sorted(set(events_s))
    if any(not math.isfinite(t) or t<0 for t in ts): raise ValueError('invalid event')
    j=0
    for i in range(math.ceil(fps*duration_s)):
        t=i/fps
        while j<len(ts) and ts[j]<=t:j+=1
        age=t-ts[j-1] if j else None
        if age is None or (cutoff_s is not None and age>cutoff_s): yield 0.
        else:yield follow(1.,0.,age,half_ms)

if __name__=='__main__':
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[3]
    sim=json.loads(next(root.glob('b-vibe/b004*/comic-remotion/src/v4/simData.json')).read_text())
    hits=[e['t'] for e in sim['events'] if e['type']=='brick_pop']
    half=1000*math.log(2)/12
    fps=sim['fps']
    track=list(pulse_track(hits,half,fps,14.3,.75))
    truth=[max([math.exp(-12*(i/fps-e)) for e in hits if 0<=i/fps-e<=.75]+[0]) for i in range(len(track))]
    err=max(abs(x-y) for x,y in zip(track,truth))
    assert err<1e-12 and not any(pulse_track([],20,60,1))
    assert list(pulse_track([.1,.1],50,10,.3))==[0.,1.,.25]
    for hz in [24,30,60,120]:
        a=0
        for _ in range(hz//2):a=follow(a,1,1/hz,1000*math.log(.5)/math.log(.95)/60)
        assert abs(a-(1-.95**30))<1e-12
    print(f'{len(track)} frames, max error {err:.3g}')
