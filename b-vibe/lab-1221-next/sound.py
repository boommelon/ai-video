"""Original procedural Foley, sound design and music. Run on the rendering PC."""
from pathlib import Path
import sys
import wave
import numpy as np, scipy.signal as sig
from numpy import pi,exp,sin,cos

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'_lib'))
from canvas_audio import SR, axis, track
from canvas_delivery import run


def mix(page,i,key,dur):
    rng=np.random.default_rng(i//2+273)
    def noise(t,low,hi):
        v=sig.sosfilt(sig.butter(2,[low,hi],btype='bandpass',fs=SR,output='sos'),rng.normal(size=len(t)))
        return v/np.std(v)
    def synth(freq):return sin(np.cumsum(freq)*(2*pi/SR))
    full=axis(dur)
    y,place=track(dur)
    def keytone(at,f,vol,pan,d=1.3):
        t=axis(d)
        s=(sin(2*pi*f*t)+.37*sin(2*pi*f*2.005*t)*exp(-t*5)+.19*sin(2*pi*f*4.13*t)*exp(-t*21))
        place(at,s*exp(-4*t/d)*(1-exp(-t*240)),vol,pan)
    if i<2:
        # Winding motor, tracking fly, instant camera, and a small incredulous mew.
        for a,nt in enumerate([523,659,784,0,392,0,494,523,659,0,587,0,494,659,784,0,880,0,784,0,0,0]):
            if nt:
                keytone(a*.19,nt,.19,.12,.27)
                if a%2==0:keytone(a*.19,nt/4,.21,-.15,.46)
        t=axis(4.1)
        loc=np.array(page.evaluate('Array.from({length:411},(_,i)=>flyX(i/100))'))
        pan=(np.interp(t,np.arange(411)/100,loc)-270)/200
        buzz=synth(207+28*sin(t*21)+56*pan)
        place(0,(buzz+.45*(2*buzz*buzz-1))*(.4+.45*sin(t*13)**2)*np.minimum(1,t*3),.064,pan)
        for a,f,b in [(.53,1290,1590),(2.12,371,850),(2.63,760,282),(3.21,303,660),(3.87,560,966)]:
            t=axis(.34)
            place(a,synth(f+(b-f)*sin(t*5)+15*sin(80*t))*sin(pi*t/.34)**2,.16 if a>.6  else .04,.25*sin(a*7))
        for a in [0,.53,4.133,4.224,4.46,7.3,7.39]:
            t=axis(.22)
            place(a,(.41*noise(t,1250,9200)+synth(717*exp(-t*17)))*exp(-49*t),.75 if a>=4 else .25,-.13)
        t=axis(.63)
        place(4.21,(noise(t,780,5465)*.14+synth(98+71*t+7*sin(t*138))*.21)*sin(pi*t/.63),.66,.18)
        for a,f in [(4.83,784),(4.96,988),(5.13,1174),(5.44,392),(6.59,523),(6.75,660),(6.87,784),(7.36,1046)]:
            keytone(a,f,.22,.53,.56)
        t=axis(.74)
        freq=np.interp(t,[0,.15,.24,.5,.74],[415,668,704,536,360])+8*sin(t*66)
        m=synth(freq)+.51*synth(freq*2)+.12*synth(freq*3)
        place(5.12,m*sin(pi*t/.74)**2,.2,.48)
        t=axis(.85)
        # Pizzicato and a rubbery rise. Identical timing for the seated control.
        f=230+370*t+81*sin(16*t)
        place(5.71,(synth(f)+.33*synth(f*2.02))*sin(pi*t/.85)**1.8,.14,.42)
        keytone(6.59,131,.23,0,.46)
    elif i<4:
        events=page.evaluate("a=>hits(a)",i%2)
        for ch in [-1,1]:
            place(0,.64*noise(full,340,3200)+.23*noise(full,4200,6100),.017,ch)
        for _ in range(430):
            t=axis(.052)
            place(rng.uniform(0,9),noise(t,1230,7600)*exp(-t*88),rng.uniform(.003,.036),rng.uniform(-1,1))
        for ev in events:
            at,x,j,f=[ev[k] for k in ['t','x','j','freq']]
            pan=(x-270)/337
            if j<0:
                t=axis(.28)
                m=noise(t,580,4800)*exp(-t*27)+.43*synth(110+317*exp(-t*86))*exp(-t*29)
                place(at,m,.24,pan)
                for offset in [.024,.059,.091]:
                    place(at+offset,synth(460+t*2679)*exp(-t*72),.126,pan)
                continue
            t=axis(1.3)
            a=(1-exp(-520*t))
            m=sum(gain*sin(2*pi*f*ratio*t)*exp(-speed*t) for ratio,gain,speed in [(1,.75,3.96),(2.02,.26,6.3),(2.68,.29,8.6),(4.54,.13,15)])
            m+=noise(t,2200,9100)*exp(-t*120)*.139
            m+=synth(610+1610*(1-exp(-28*t)))*exp(-t*31)*.45
            place(at,a*m,.46,pan)
            place(at+.069,a*m,.067,-pan)
    else:
        br=page.evaluate("a=>breakAt(a)",i%2)
        for k,f in enumerate([110,164.81,220.5,329.628]):
            t=axis(dur)
            s=sin(t*2*pi*f+.41*cos(4*t+k))+.14*sin(t*4*pi*f)
            place(0,s*(.11+.022*sin(1.84*t+k))*np.clip((5.25-t)/.68,.08,1) if br else s*.08,1,(-1)**k*.52)
        t=axis(1.62)
        place(0,synth(244+231*sin(t*.98))*sin(pi*t/1.62)**1.7,.122,-.5)
        for at,f in [(0,440),(.37,554.365),(1.16,659.255),(2.54,880)]:
            keytone(at,f,.21,(at-1)/2,1.85)
        end=br or 4.8
        data=page.evaluate("([i,n])=>Array.from({length:n},(_,k)=>{let t=k/120,h=demoHands(t,i);return strain(h.a,h.b,t-h.start)})",[i%2,610])
        t=axis(end-2.54)
        pull=np.interp(t+2.54,np.arange(len(data))/120,data)
        tone=245+pull*359+6*sin(t*36)
        m=(synth(tone)+.24*synth(tone*1.996)+.16*synth(tone*2.012))*(.13+.147*pull)
        place(2.54,m*np.clip(t*9,0,1)*np.clip((end-2.54-t)*110,0,1),1,-.5+.45*t)
        if br:
            t=axis(.6)
            m=noise(t,760,7200)*exp(-42*t)*.43+synth(108+965*exp(-t*39))*exp(-24*t)
            place(br,m,.79)
            for k in range(49):
                at=br+rng.uniform(.06,.69)
                keytone(at,rng.uniform(840,2860),rng.uniform(.01,.086),rng.uniform(-1,1),.25)
            for k in [0,1]:
                t=axis(.34)
                place(br+1.12+.27*k,synth((274+114*k)*(1+1.05*sin(13*t)))*exp(-10*t),.34,k-.5)
                keytone(br+1.13+.27*k,659.26*(1+k*.33),.22,k-.5,1.26)
        else:
            t=axis(.65)
            place(4.8,synth(352+238*cos(8*t))*exp(-4*t),.33,.6)
            for k,f in enumerate([440,659.25,880,1108.73]):
                keytone(5.32+k*.23,f,.18,.65-.17*k,1.84)

    for c in range(2):
        rt=[.21,.63,.94][i//2]
        t=axis(rt)
        room=rng.normal(size=len(t))*np.exp(-5*t/rt)*(t>.03)
        y[:,c]+=sig.fftconvolve(y[:,c],room/np.linalg.norm(room))[:len(full)]*(.33 if i>=4 else .16)
    y=np.tanh(y/(np.std(y)*3.05))*np.clip((dur-full[:,None])/.18,0,1)*np.clip(full[:,None]/.003,0,1)
    with wave.open(key+'.wav','wb') as w:
        w.setparams((2,2,SR,0,'NONE',''));w.writeframes((y*28700).astype('<i2').tobytes())


def finish(*args):
    from render import batch
    return batch.finish(*args)
