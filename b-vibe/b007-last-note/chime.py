"""Original mallet score. Frame events excite individual damped partials."""
from clockwork import *
import sys
from mux import *
from scipy.signal import fftconvolve
def music(k):
    rng=np.random.default_rng(276)
    n=800*LENGTH
    x=np.zeros((n,2))
    pitches=[24,21,19,16,14,12,9,7,4,2,0]
    def strike(f,hz,vol,decay=.24,pan=0,mode='bell'):
        i=f*800
        t=np.arange(min(n-i,int(decay*6*SR)))/SR
        w=2*pi*hz*t
        if mode=='bell':
            y=np.sin(w)+.26*np.sin(2.002*w)*np.exp(-t*5)+.17*np.sin(3.998*w)*np.exp(-t*16)+.125*np.sin(5.41*w)*np.exp(-t*26)
            y+=rng.normal(size=len(t))*.16*np.exp(-t*124)
        elif mode=='bass':
            y=np.sin(w+1.4*(1-np.exp(-50*t)))+.23*np.sin(2*w)+.14*np.sin(3*w)
        else:
            y=np.sin(w+14*(1-np.exp(-t*55)))+.34*rng.normal(size=len(t))*np.exp(-92*t)
        sig=vol*y*np.exp(-t/decay)*np.minimum(1,t*600)
        x[i:i+len(t)]+=sig[:,None]*np.array([1-pan,1+pan])
    rows=score(k)
    for j,events in enumerate(rows):
        pitch=220*2**(pitches[j]/12)
        for idx,frame in enumerate(events):
            loud=(.225 if j==10 else .128)
            if idx in (0,len(events)-1):loud*=.66
            if j==10 and idx==len(events)-1:loud=.52
            strike(frame,pitch,loud,.105 if idx!=len(events)-1 else .157,(j-5)*.062)
        strike(pluck(k,j),pitch*2,.21,.29,(j-5)*.055)
    for seq,frame in enumerate(rows[0]):
        hz=110*2**([0,-5,-7,-8,-7,-5,0][seq]/12)
        strike(frame,hz,.30,.31,mode='bass')
        strike(frame,54,.29,.129,mode='kick')
        if 1<=seq<=5:
            strike(frame,hz*1.5,.16,.25,mode='bass')
    for f in rows[6][1:-1:2]:strike(f,116,.077,.048,mode='kick')
    end=final(k)
    if end!=LOCK: strike(end,55,.52,.28,mode='kick')
    strike(end,110,.35,.56,mode='bass')
    strike(pluck(k,0)+6,880,.14,.54)
    strike(pluck(k,0)+6,440,.16,.56)
    # Short stereo room. Trim to picture, leaving a controlled release.
    for c in range(2):
        t=np.arange(SR)/SR
        ir=rng.normal(size=len(t))*np.exp(-t*6.6)*np.minimum(1,np.maximum(0,t-.013)*420)
        ir*=.265/np.linalg.norm(ir)
        x[:,c]+=fftconvolve(x[:,c],ir)[:n]
    return np.tanh(x*1.37)*np.minimum(1,np.arange(n)[::-1]/25920)[:,None]
for k in sys.argv[1:]:
    export(k,music(k),LENGTH)
