"""Fight study, 192 frames at 24 fps. Original synthesis, no samples.
Run python score.py. The two stems share a linear gain; score.wav additionally
uses a soft clipper. All times below are seconds on the picture clock.
"""
import numpy as np
from scipy.signal import sosfilt, butter, fftconvolve
from scipy.io.wavfile import write

sr = 48000
n = sr * 8
pi2 = 2*np.pi
rng = np.random.default_rng(122302)
rand = rng.uniform
m = np.zeros((n,2))
x = np.zeros_like(m)
bus = m
def time(d):
    return np.arange(round(sr*d))/sr

def filt(y,a,b):
    return sosfilt(butter(2,[a,b],fs=sr,btype='bandpass',output='sos'),y,axis=0)

def unit(y):
    return y/np.sqrt(1e-10+np.mean(y*y))

def noise(t,a,b):
    return unit(filt(rng.normal(size=len(t)),a,b))

def phase(f):
    return pi2/sr*np.cumsum(f)

def env(t,r,d):
    return np.clip(t/r,0,1)*np.clip((len(t)/sr-t)/d,0,1)

def put(at,y,g=1,p=0):
    i = round(at*sr)
    j = min(n,i+len(y))
    if i>=n or j<=0: return
    seg=y[max(0,-i):j-i].copy()
    # Anti-click release; the beginning may be a deliberate attack.
    k=min(160,len(seg))
    seg[-k:]*=np.linspace(1,0,k)
    bus[max(0,i):j] += seg[:,None]*(g*np.sqrt([1-p,1+p]))

def drum(at,g=1,f=62,p=0):
    # Drumhead modes, shell rattle, beater and rim.
    t=time(.95)
    f*=rand(.984,1.016)
    a=phase(f*(1+.47*np.exp(-t*25)+1.55*np.exp(-t*250)))
    y=np.sin(a)*np.exp(-6.8*t)
    for mult,amp,dec in [(1.55,.52,10),(2.19,.45,13),(2.98,.26,19),(4.16,.24,28),(7.6,.16,40)]:
        y+=amp*np.sin(mult*a+rand(-2,2))*np.exp(-dec*t)
    y+=.42*noise(t,220,900)*np.exp(-24*t)+.42*noise(t,1300,6200)*np.exp(-130*t)
    put(at,np.tanh(1.5*y)*env(t,.00065,.10),g,p)

def chime(at,f,g,p=0):
    t=time(2.9)
    y=np.zeros(len(t))
    for b,a,d in [(1,1,1),(1.51,.3,1.2),(2.03,.6,1.6),(2.76,.4,2.7),(4.08,.4,3.2),(5.45,.32,4),(8.12,.25,7),(10.8,.28,8),(13.61,.13,11)]:
        if f*b>18000: continue
        y+=a*np.exp(-t*d)*np.sin(pi2*f*b*t)*(1+.25*np.cos(pi2*t*b*1.7))
    put(at,y*env(t,.0015,.45),g,p)

def pluck(at,f,g,p):
    # Inharmonic steel string with a brief slide and pick scrape.
    t=time(.76)
    a=phase(f*(1+.010*np.exp(-51*t)+.004*np.sin(31*t)))
    y=np.zeros_like(t)
    pos=rand(.155,.235)
    for k in range(1, min(23,int(15000/f))):
        h=k*np.sqrt(1+.00006*k*k)
        body=.55+.8*np.exp(-((f*k-1050)/600)**2)
        y+=np.sin(pi2*.5*k*pos)*body*np.sin(a*h)*np.exp(-t*(5+k*1.7))/k**.58
    y+=.24*noise(t,2200,8000)*np.exp(-95*t)
    put(at,np.tanh(y*2.4)*env(t,.0008,.08),g,p)

def strings(at,f,d,g,p,bright=False):
    # Bowed section. Individual attacks, pitch drift and bow hair.
    t=time(d+.076)
    y=np.zeros_like(t)
    for detune in [-.006,-.002,.003,.0065]:
        a=phase(f*(1+detune+.003*np.sin(rand(27,35)*t+rand(0,6))-
                   rand(.005,.019)*np.exp(-t*65)))+rand(-3,3)
        y+=np.arctan2(.91*np.sin(a),1-.91*np.cos(a))
    y=unit(filt(y,70,4900 if bright else 2150))+.08*noise(t,1800,5800)
    e=env(t,.024,.1)*(.67+.56*np.exp(-t*12))
    put(at,np.tanh(.95*y)*e,g,p)

def reed(at,f,d,g,p=0):
    # Double reed solo, breath, portamento and time-varying nasal formants.
    t=time(d+.035)
    v=np.sin(pi2*6.3*t+.65)
    a=phase(f*(1-.093*np.exp(-t*75)+.014*v*np.minimum(t*8,1)+
               .003*noise(t,15,36)))
    y=np.zeros_like(t)
    for k in range(1,min(19,int(16000/f))):
        q=k*f
        form=.46+1.5*np.exp(-((q-1250)/550)**2)+1.12*np.exp(-((q-2800)/610)**2)
        y+=np.sin(k*a+.23*k*k)*form/k**.78
    y=unit(y)+.082*noise(t,2300,6800)
    put(at,np.tanh(y)*env(t,.017,.052)*(1+.09*v),g,p)

def horn(at,f,d,g,p=0):
    t=time(d+.13)
    a=phase(f*(1-.056*np.exp(-25*t)+.002*np.sin(29*t)))
    b=.9-.48*np.exp(-26*t)
    y=np.arctan2(b*np.sin(a),1-b*np.cos(a))
    y+=.65*np.arctan2(b*np.sin(1.504*a),1-b*np.cos(1.504*a))
    y+=.22*np.sin(a*2.01)+.075*noise(t,210,800)
    put(at,np.tanh(1.7*y)*env(t,.042,.153),g,p)

D,F,G,A,C,H=293.665,349.228,391.995,440.,523.251,587.33

# Low temple bell and incomplete motif, first downbeat at takeoff.
chime(.002,D/2,.15,-.16)
horn(.002,D/4,1.27,.34)
strings(.11,A/2,1.23,.18,.48)
for at,f,g in [(.125,D,.37),(.5,F,.42),(.75,G,.49),(1.0,A,.58),(1.133,G,.29)]:
    pluck(at,f,g,-.38)
    pluck(at+.014,f*.502,g*.58,.4)
for at,g,f,p in [(0,.84,58,0),(.496,.36,87,-.4),(.75,.45,69,.28),
                 (1,.55,74,0),(1.128,.31,105,.31),(1.25,.52,98,-.32)]:
    drum(at,g,f,p)

# The same contour is passed up through the ranks, now in sixteenths.
for i,f in enumerate([D,D,A,D,F,F,C,F,G,G,H,G,A,G,A,C,H,A,C,H,H,C]):
    at=1.5+i*.125
    if i%2==0:
        strings(at,f*.5,.151,.36,-.42)
        strings(at+.009,f*.25,.15,.34,.33)
    pluck(at+rand(0,.007),f,[.39,.165,.31,.19][i%4],(-1)**i*.48)
for at,f in [(1.5,D),(2,F),(2.5,G),(3,A),(3.5,C)]:
    horn(at,f*.25,.40,.38)
    strings(at,f,.42,.22,.43)
    drum(at,.78,59)
    drum(at+.018,.38,87,-.46)
for i in [3,6,7,9,11,13,14,15,17,18,19,20,21]:
    drum(1.5+.125*i,.35 if i%2 else .54,rand(90,134),rand(-.6,.6))
for i in range(4):
    drum(4+i*.0625,.31+.09*i,94+10*i,(-1)**i*.3)

# Pull the orchestra from the contact, then answer with the complete motif.
chime(4.512,D*.5,.125)
drum(4.53,.86,52)
drum(5.125,.84,80)
for i,(f,d) in enumerate([(D,.25),(F,.125),(G,.125),(A,.375),(C,.125),(H,.5),(A,.125),(C,.125),(H,.25)]):
    at=[5.5,5.75,5.875,6.,6.375,6.5,7.,7.125,7.25][i]
    reed(at,f,d,.40,-.09)
    strings(at+.008,f,d,.28,.51,True)
    strings(at,f*.501,d,.35,-.56,True)
    pluck(at,f*2,.24,.33)
for at,f in [(5.5,D),(6.,F),(6.5,G),(7.,D)]:
    horn(at,f/4,.44,.62)
    strings(at,A/2,.415,.28,.34,True)
    drum(at,.93,57)
    drum(at+.011,.51,84,.43)
    drum(at+.25,.49,113,-.38)
    drum(at+.375,.41,96,.23)
    for i in range(4):
        pluck(at+i*.125,f/2,.33,-.37)
chime(5.504,A,.089,.38)
chime(6.504,H,.075,-.27)

# Physical accents.
bus=x
def rush(at,d,g,lo,hi,p=0,swipe=0):
    # Asymmetric air pass around the closest approach with moving source pan.
    t=time(d)
    z=t/d-.68
    a=np.exp(-np.abs(z)*np.where(z<0,6,12))
    y=(noise(t,lo,hi)*.58+noise(t,lo,lo*2)*.59)*a
    y+=noise(t,hi,hi*1.8)*.18*a*a
    y*=env(t,.06,.075)
    if swipe:
        u=np.clip(.5+2*z,0,1)
        put(at-d*.68,y*np.sqrt(u),g,.93*swipe)
        put(at-d*.68,y*np.sqrt(1-u),g,-.93*swipe)
    else: put(at-d*.68,y,g,p)

def boom(at,g,base):
    t=time(1.44)
    a=phase(base+72*np.exp(-t*16)+126*np.exp(-t*80))
    y=(np.sin(a)+.4*np.sin(2*a)+.18*np.sin(3*a))*np.exp(-t*3.9)
    y+=noise(t,38,160)*.32*np.exp(-t*3.6)
    put(at,np.tanh(1.55*y)*env(t,.004,.17),g)

def rocks(at,g,p,number):
    t=time(1.13)
    put(at,noise(t,62,355)*np.exp(-t*3.7)*env(t,.007,.1),g*.69,p)
    put(at,noise(t,355,1580)*np.exp(-t*12)*env(t,.001,.12),g*.56,p)
    for j in range(number):
        u=time(rand(.038,.154))
        f=rand(420,3300)
        b=(np.sin(pi2*f*u)+.43*np.sin(pi2*f*1.62*u))*.55
        b+=noise(u,.48*f,2.1*f)
        a=rand(0,1)**2
        put(at+a*.66,b*np.exp(-u*rand(61,180))*env(u,.0004,.013),
            g*rand(.15,.73)*(1-.65*a),np.clip(p+rand(-.58,.58),-.91,.91))

def crash(at,g,p=0):
    t=time(.72)
    put(at,noise(t,3400,12800)*np.exp(-6*t)*env(t,.002,.075),g,p)

t=time(8)
for p in [-.78,.78]:
    wind=noise(t,80,390)+.35*noise(t,390,1300)
    put(0,wind*np.interp(t,[0,1.3,1.6,3.5,4.25,4.49,4.6,5.5,7.5,8],
                         [.05,.022,.096,.12,.017,.002,.087,.038,.044,.013]),1,p)
rush(1.35,1.38,.33,110,1350)
rocks(1.5,.53,-.19,39)
boom(1.511,.74,46)
crash(1.506,.14)
for at,d,g,f,s in [(1.77,.49,.35,260,1),(2.11,.45,.27,185,-1),
                   (2.34,.36,.17,370,1),(2.6,.62,.57,130,-1),
                   (2.93,.43,.23,330,1),(3.25,.58,.28,230,-1),
                   (3.5,.39,.42,140,1),(4.203,.62,.28,270,-1)]:
    rush(at,d,g,f,f*7,swipe=s)
chime(3.508,661,.093,.28)
# Air cut arrives 46 ms before metal meets the palm.
rush(4.483,.218,.63,220,3400,swipe=1)
t=time(.86)
a=phase(462+180*np.exp(-110*t))
steel=sum(np.sin(k*a)*np.exp(-t*r)*g for k,r,g in
          [(1,6,.52),(1.76,7,.67),(2.97,8,.55),(4.51,11,.49),(7.21,14,.38),(11.49,27,.28)])
put(4.5,steel*env(t,.0003,.13),.82)
put(4.5,noise(t,480,8200)*np.exp(-76*t)*env(t,.0002,.06),.99)
put(4.501,noise(t,160,980)*np.exp(-19*t)*env(t,.001,.06),.83)
boom(4.511,1.62,44)
crash(4.531,.26)
rush(4.784,.68,.42,88,1040)
rush(5.125,.49,.58,170,1750,swipe=-1)
boom(5.125,.85,64)
chime(5.127,294,.16,-.12)
crash(5.5,.20,-.29)
boom(5.5,.68,52)
for at,p,g in [(6.,-.48,.46),(6.375,.42,.52),(6.75,0,.64)]:
    rocks(at,g,p,48)
    boom(at+.028,g,42)
rush(7.278,.69,.36,110,1070,swipe=1)
chime(7.5,440,.147,.23)

def room(y,wet):
    out=y.copy()
    t=time(1.68)
    for c in (0,1):
        ir=(noise(t,130,3300)*np.exp(-4.4*t)+.24*noise(t,3300,7400)*np.exp(-9*t))
        ir*=np.clip((t-.018)/.041,0,1)
        ir/=np.linalg.norm(ir)
        for d,g in [(.038,.28),(.074,-.17),(.114,.15)]:
            ir[round((d+rand(-.005,.005))*sr)]+=g
        out[:,c]+=fftconvolve(.77*y[:,c]+.23*y[:,1-c],ir)[:n]*wet
    return filt(out,31,17700)

def gate(y,points):
    t=time(8)
    a,b=zip(*points)
    return y*np.interp(t,a,b)[:,None]

m=gate(room(m,.22),[(0,1),(1.4,1),(1.5,.85),(4.216,.92),(4.25,.008),
            (4.491,.008),(4.5,.93),(5.49,.85),(5.5,1),(7.477,1),(7.5,0)])
x=gate(room(x,.19),[(0,1),(4.219,1),(4.26,.09),(4.39,.09),(4.475,1),
           (5.44,1),(5.5,.83),(7.428,.93),(7.5,.68),(7.84,.62),(8,0)])
y=m+x
def save(name,z):
    write(name+'.wav',sr,np.round(np.clip(z,-1,1)*32766).astype(np.int16))

gain=.94/max(np.max(np.abs(m)),np.max(np.abs(x)),np.max(np.abs(y)))
save('music',m*gain)
save('fx',x*gain)
mix=.94*np.tanh(y*.62)
save('score',mix)
for a,b in [(0,1.5),(1.5,3.5),(3.5,4.25),(4.25,4.45),(4.5,4.65),
            (4.65,5.125),(5.125,5.5),(5.5,7.5),(7.5,8)]:
    q=mix[round(sr*a):round(sr*b)]
    print('%5.3f - %5.3f s   RMS %5.1f dBFS'%(a,b,10*np.log10(np.mean(q*q)+1e-12)))
