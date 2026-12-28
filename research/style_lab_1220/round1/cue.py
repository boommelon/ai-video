"""Choose a source music window for a frame-indexed event list. Does not rewrite media."""
from bisect import bisect_left
from pathlib import Path
import json
def select(events,peaks,start_min,start_max,reference,length,goal='last',tolerance=3):
    if goal not in ('many','last','fixed') or not 0<=start_min<=reference<=start_max or tolerance<0:raise ValueError('window')
    if not events or sorted(events)!=list(events) or not 0<=events[0]<=events[-1]<length:raise ValueError('events')
    peaks=sorted(set(peaks))
    def match(t):
        sub=peaks[bisect_left(peaks,t):bisect_left(peaks,t+length)]
        i=0
        pairs=[]
        for h in events:
            i=bisect_left(sub,t+h-tolerance,i)
            if i<len(sub) and sub[i]<=t+h+tolerance:
                pairs.append([h,sub[i]])
                i+=1
        d=min((abs(y-t-events[-1]) for y in sub),default=None)
        score=((length if d is None else d) if goal=='last' else 0,-len(pairs),abs(t-reference),t)
        return score,dict(start_frame=t,nearest_last_frames=d,pairs=pairs)
    if goal=='fixed':return match(reference)[1]
    return min(map(match,range(start_min,start_max+1)),key=lambda r:r[0])[1]
if __name__=='__main__':
    data=json.loads(Path('../replay/data.json').read_text())
    events=json.loads(Path('events.json').read_text())
    result={}
    for scene,hits in events.items():
        for k,p in data['peaks'].items():
            for goal in ['fixed','many','last']:
                r=select(hits,p,486,546,516,360,goal)
                result[f'{scene}-{k}-{goal}']=r
                assert len({y for x,y in r['pairs']})==len(r['pairs'])
                assert all(abs(x+r['start_frame']-y)<=3 for x,y in r['pairs'])
    assert select([1,2,6],[4],0,0,0,10)['pairs']==[[1,4]]
    assert select([1,8],[],0,6,4,10)['nearest_last_frames'] is None
    assert select([0,9],[2,13],3,3,3,10)['pairs']==[]
    Path('cues.json').write_text(json.dumps(result,indent=1))
