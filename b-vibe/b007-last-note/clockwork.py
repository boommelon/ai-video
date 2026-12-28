"""Horizontal resonators. Frame indices are also the score, at 800 samples/frame."""
import numpy as np
import json
from math import sin,pi
from functools import lru_cache
N=11
START=22
LOCK=514
DELAY=37
FPS=60
LENGTH=684
@lru_cache(None)
def phase(k,j):
    # Travel is monotone in phase. Red slider starts braking before the final target.
    u=(np.arange(LENGTH)-START)/(LOCK-START)
    if k!='linear':
        # Expand the last 18% gradually; continuous position and speed at the join.
        z=np.maximum(0,u-.70)/.30
        u=(u-.30*.43*z*z)/.871
    u=np.minimum(1,u)
    h=6+j
    q=u*h
    q[LOCK:]=h
    if j==N-1 and k!='together':
        start=np.where(q<h-1)[0][-1]+1
        q[start:]=h-1+np.clip((np.arange(start,LENGTH)-start)/(LOCK+DELAY-start),0,1)
    return q
@lru_cache(None)
def score(k):
    rows=[]
    for j in range(N):
        q=phase(k,j)
        hits=[int(np.argmin(abs(q-i))) for i in range(7+j)]
        assert hits[0]==START and hits[-1]==LOCK+(DELAY if k!='together' and j==N-1 else 0)
        rows.append(hits)
    return rows
def xx(k,j,f):
    return 518+int(round(348*sin(pi*phase(k,j)[f])))
def final(k):
    return LOCK+(0 if k=='together' else DELAY)
def pluck(k,j):
    return final(k)+6+(N-1-j)*5
if __name__=='__main__':
    for k in ['together','linear','coda']:
        print(k,[r[-2:] for r in score(k)])
        open(k+'.json','w').write(json.dumps(dict(fps=FPS,hits=score(k),response=[pluck(k,j) for j in range(N)]),indent=1))
