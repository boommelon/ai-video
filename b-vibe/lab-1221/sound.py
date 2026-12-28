"""Kenney footsteps and original procedural Foley, sound design and music. Run on the rendering PC."""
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
        # Rain-free street, foliage overhead. Two distinct soles at left and right.
        for ch in [-1,1]:
            env=.6+.13*sin(full*1.6+ch)+1.2*exp(-((full-3.5)**2)/.26)
            place(0,(noise(full,94,560)*.026+noise(full,1220,4100)*.005)*env,1,ch)
        bank={}
        for filename in Path('foley').glob('footstep*.ogg'):
            a=np.frombuffer(run('-i',str(filename),'-ac','1','-ar','48000','-f','f32le','-').stdout,dtype='<f4')
            onset=np.where(abs(a)>.095*abs(a).max())[0][0]
            a=a[max(0,onset-80):][:int(.35*SR)]
            a=a/np.max(abs(a))
            bank[filename.stem]=a
        def step(k,kind,speed):
            a=bank[f'footstep_{kind}_{k%5:03d}']
            return np.interp(axis(.36)*speed*SR,np.arange(len(a)),a,right=0)
        steps=page.evaluate('contact')
        for j,seq in enumerate(steps):
            for k,(at,dist) in enumerate(seq):
                t=axis(.36);light=(j==0)
                age=np.clip((at-3)/1.2,0,1)
                f=((296-102*age) if light else (126-17*age))*rng.uniform(.93,1.07)
                h=sin(2*pi*f*(t+.011*(1-exp(-110*t))))+.41*sin(2*pi*f*1.93*t)
                toe=exp(-t*47)*(1-exp(-t*1200))
                scuff=noise(t,970 if light else 490,7300 if light else 3250)
                mat=toe*(.76*h+.38*scuff)+.22*noise(t,140,680)*exp(-t*26)
                tail=exp(-np.maximum(0,t-.05)*27)*(t>.05)
                mat+=scuff*(.13 if light else .19)*tail
                mat+=.23*np.roll(h*toe,round((.045 if light else .082)*SR))
                if not light and at>4:mat+=scuff*.11*sin(pi*t/.36)**2
                muted=(i==1 and light and 20<=k<=22)
                if not muted:
                    speed=(1.23-.12*age if light else .95-.026*age)+.036*sin(k*5.4)
                    x=step(k*3+j,'carpet' if light else 'concrete',speed)
                    x+=step(3*k+2,'concrete' if light else 'wood',speed)*(.30 if light else .21)
                    x*=.78+.16*sin(k*2.9)
                    x+=mat*(.066 if light else .095)
                    place(round(at*30)/30,x,.69 if light else .76,(-.68 if light else .67)*(1-.53*(at>7.6)))
                    if light and k in (20,21):
                        place(at-.12,scuff*sin(pi*t/.36)**4,.037,-.57)
        for a,f in [(0,392),(.48,493.88),(1,587.33),(1.92,329.63),(2.55,293.66),(3.52,196),(4.42,246.94),(5.12,293.66),(5.94,246.94),(7.82,196),(8.54,293.66),(9.2,329.63),(9.86,246.94),(10.52,196)]:
            keytone(a,f,.085,-.14,1.74)
            keytone(a+.019,f/2,.073,.29,1.7)
        for a in [7.82,8.54,9.2,9.86,10.52]:
            keytone(a,392,.07,-.37,1.23)
    elif i<4:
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
            place(a,synth(f+(b-f)*sin(t*5)+15*sin(80*t))*sin(pi*t/.34)**2,.16 if a>.6 and i==2 else .04,.25*sin(a*7))
        for a in [0,.53,4.133,4.224,4.46]:
            t=axis(.22)
            place(a,(.41*noise(t,1250,9200)+synth(717*exp(-t*17)))*exp(-49*t),.75 if a>=4 else .25,-.13)
        t=axis(.63)
        place(4.21,(noise(t,780,5465)*.14+synth(98+71*t+7*sin(t*138))*.21)*sin(pi*t/.63),.66,.18)
        for a,f in [(4.74,784),(4.83,988),(4.94,1174),(5.36,392),(6.54,523.25)]:
            keytone(a,f,.26,-.1,.55)
        t=axis(.69)
        freq=np.interp(t,[0,.16,.24,.5,.69],[460,730,754,550,431])+9*sin(t*57)
        m=synth(freq)+.51*synth(freq*2)+.12*synth(freq*3)
        place(5.74,m*sin(pi*t/.69)**2,.22,.48)
        keytone(6.55,131,.23,0,.33)
    else:
        for ch in [-1,1]:
            a=.78+.32*sin(full*1.36+ch*.3)
            place(0,a*(noise(full,60,228)*.11+noise(full,600,1780)*.016),1,ch)
        for j in range(78):
            t=axis(.31)
            place(rng.uniform(0,7.94),synth(rng.uniform(530,2700)*(1+.75*t))*exp(-t*27)*(1-exp(-t*250)),rng.uniform(.012,.084),rng.uniform(-1,1))
        for a,f,de,pan in [(0,55,5.98,-.1),(.16,82.41,6.6,.04),(1,110,5.5,-.6),(3.27,164.8,4.7,.67),(4.4,246.94,3.6,.48),(5.27,329.63,2.71,-.44)]:
            t=axis(de)
            place(a,sin(2*pi*f*t+.33*sin(7*t))*sin(pi*t/de)**1.7,.21,pan)
        for a,f,de,pan in [(.65,174,3.9,-.45),(3.72,353,2.66,.56),(5.53,170,2.44,-.29)]:
            t=axis(de);u=t/de
            freq=f*np.interp(u,[0,.22,.55,.77,1],[.69,1.12,1,.91,.6])*(1+.013*sin(t*12))
            note=(synth(freq)+.24*synth(2*freq)+.1*synth(3*freq))*sin(pi*u)**2
            place(a,note,.39,pan*(1.2-u));place(a+.32,note,.117,-pan)
        t=axis(2.38)
        place(5.53,noise(t,140,800)*sin(pi*t/2.38)**3,.109)
    for c in range(2):
        rt=[.43,.24,1.54][i//2]
        t=axis(rt)
        room=rng.normal(size=len(t))*np.exp(-5*t/rt)*(t>.03)
        y[:,c]+=sig.fftconvolve(y[:,c],room/np.linalg.norm(room))[:len(full)]*(.33 if i>=4 else .16)
    y=np.tanh(y/(np.std(y)*3.05))*np.clip((dur-full[:,None])/.18,0,1)*np.clip(full[:,None]/.003,0,1)
    with wave.open(key+'.wav','wb') as w:
        w.setparams((2,2,SR,0,'NONE',''));w.writeframes((y*28700).astype('<i2').tobytes())


def finish(*args):
    from render import batch
    return batch.finish(*args)
