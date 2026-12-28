"""Continuous, stereo procedural Foley keyed to the same CanvasStage event clock."""
from pathlib import Path
import json
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
from canvas_audio import track,axis,SR
from canvas_delivery import run,require,event_peaks

TAU=2*np.pi
def mix(events,key,duration):
    rand=np.random.default_rng(9009)
    T=axis(duration)
    stereo,put=track(duration,48)
    def noise(t,lo,hi):
        x=sosfilt(butter(3,[lo,hi],btype='band',fs=SR,output='sos'),rand.standard_normal(len(t)))
        return x/(np.std(x)+1e-9)
    def env(t,attack,decay):
        return np.minimum(1,t/attack)*np.exp(-t/decay)
    def sin(hz,t,phase=0):
        return np.sin(TAU*hz*t+phase)
    def metal(start,hz,amp,pan,length=.34):
        t=axis(length)
        strike=sin(hz,t)+.46*sin(hz*1.507,t)+.34*sin(hz*2.83,t)+.24*sin(hz*4.29,t)
        put(start, strike*env(t,.0015,.075)+.45*noise(t,1350,8700)*env(t,.0006,.008),amp,pan)
        put(start, sin(hz*.501,t)*env(t,.003,.09),amp*.65,-pan)
    anchors=events['anchors']
    # Start on a pizzicato attack, preserving the generated performance.
    raw=run('-i','music/sky.flac','-ar',SR,'-ac',2,'-f','f32le','-').stdout
    ace=np.frombuffer(raw,'<f4').reshape(-1,2)
    require(len(ace)==30*SR or abs(len(ace)-30*SR)<SR/8,'missing 30s music')
    low=sosfilt(butter(3,1650,fs=SR,output='sos'),ace.mean(1))
    energy=np.sqrt((low[:6*SR].reshape(-1,480)**2).mean(1))
    onset=energy-np.roll(energy,4)
    start=max(0,(np.argmax(onset[5:])+3)*480)
    music=ace[start:start+len(T)].copy().astype(float)
    music*=.17/max(.004,np.sqrt((music**2).mean()))
    music=.52*np.tanh(music/.52)
    gain=np.ones(len(T))
    for f in anchors:
        gain=np.minimum(gain,1-.75*np.clip(1-(np.abs(T-f/30)-.063)/.14,0,1))
    gain*=np.interp(T,[0,.01,14.5,16.5,16.78,17.8,19.6,21],[0,1,.94,1.14,.62,.36,.29,.13])
    stereo+=music*gain[:,None]
    # Clipped wood blocks with damped resonances and a short knock.
    def block(at,n,level,pan):
        t=axis(.196)
        wood=(sin(n,t)+.44*sin(n*1.65,t)+.26*sin(n*2.93,t))*env(t,.0007,.039)
        put(at,wood+.74*noise(t,880,5500)*env(t,.0004,.006),level,pan)
        put(at+.036,wood,.10*level,-pan)
    for row in events['count']:
        block(row['f']/30,[0,1046.5,784,523.25][row['n']],.47,.19*(row['n']-2))
    # Independent heel and toe layers. Step rate and position track the runners.
    for k,rows in enumerate(events['swarm']):
        st=events['starts'][k]/30
        t=axis((len(rows)-1)/30)
        vol=np.interp(t*30,np.arange(len(rows)),[r['rush'] for r in rows])
        pan=np.interp(t*30,np.arange(len(rows)),[r['pan'] for r in rows])
        put(st,noise(t,430,1870)*vol,.055,np.clip(1.7*pan,-.94,.94))
        for lane in range(4 if k<2 else 3):
            j=lane*2
            while j<len(rows):
                v=min(1,rows[j]['rush'])
                p=np.clip(rows[j]['pan']*1.8+.27*(lane-1.5),-.94,.94)
                t=axis(.064)
                shoe=(.43*noise(t,490,4200)+sin(rand.uniform(145,285),t))*env(t,.0008,.012)
                put(st+j/30,shoe,.048+.092*v,p)
                put(st+j/30+.019,noise(t,1340,6100)*env(t,.0006,.011),.035*v,p)
                j+=int(rand.uniform(5,9)-v*3)
    for i in range(17):
        block(.09+i*.131,rand.uniform(310,459),.057,(-1)**i*.53)
    for f in events['creak']:
        # Loaded glass. Quick hairline cracks, then a strained falling squeak.
        for j,dt in enumerate([0,.038,.122,.186]):
            t=axis(.148)
            hz=rand.uniform(1580,2360)
            click=sin(hz,t)+.54*sin(1.87*hz,t)+noise(t,3100,8100)
            put(f/30+dt,click*env(t,.00045,.012),.34/(1+j*.7),-.6)
            phase=TAU*(870*t+550*t*t+1.5*np.sin(60*t))
            put(f/30+dt,np.sin(phase)*env(t,.004,.066),.106,-.43)
    for f in [276,396]:
        t=axis(.235)
        put(f/30,noise(t,750,4700)*env(t,.012,.088),.098,.7 if f>300 else -.7)
    # Resonant low hit, broadband fracture, shards with independent decay/pan and air tail.
    for k,f in enumerate(events['hits']):
        at=f/30
        t=axis(1.03)
        power=[.97,1,1.05,1.13][k]
        phase=TAU*(32*t+33*.077*(1-np.exp(-t/.077)))
        put(at,np.tanh(1.55*np.sin(phase))*env(t,.002,.22),power*.91)
        put(at,np.sin(2*phase)*env(t,.001,.09),.34)
        put(at,noise(t,670,11000)*env(t,.0008,.014),power*.53,.25)
        put(at,noise(t,2550,9700)*env(t,.0008,.039),power*.22,.55)
        for j in range(68):
            a=rand.uniform(2500,11000)
            dr=rand.uniform(.016,.095)
            tt=axis(5*dr)
            delay=rand.power(.48)*.47
            glass=(sin(a,tt)+.48*sin(.963*a,tt)+.16*sin(a*.48,tt))*env(tt,.0009,dr)
            put(at+delay,glass,rand.uniform(.027,.094),rand.uniform(-.65,1))
        for channel in [-1,1]:
            t=axis(1.05)
            gust=noise(t,180,1440)+.3*noise(t,2350,5700)
            put(at+.016,gust*env(t,.094,.24),.115,.62*channel)
        t=axis(.41)
        # Comic elastic whistle, falling into the open shaft.
        sweep=TAU*(1370*t-1380*t*t+.32*sin(13,t))
        put(at+.046,(np.sin(sweep)+.26*np.sin(2*sweep))*env(t,.038,.19),.19,.42)
        if k==3:
            put(at+.085,np.sin(TAU*(84*t+9*(1-np.exp(-23*t))))*env(t,.002,.12),.43,-.44)
    for f in events['cups']:
        t=axis(.38)
        chime=sum(sin(Hz,t)*amp*env(t,.0009,dec) for Hz,amp,dec in
                  [(1490,1,.092),(2803,.56,.079),(3530,.45,.066),(5990,.25,.03)])
        put(f/30,chime+.37*noise(t,980,5200)*env(t,.0006,.009),.39,-.46)
        put(f/30+.051,chime,.057,.32)
    # D major flourish and a spread, sustained major sixth chord.
    st=events['win']/30
    for j,hz in enumerate([587.33,739.99,880,1174.66]):
        metal(st+j*.118,hz,.32 if j==0 else .19,(-1)**j*.41)
    st=events['review']/30
    block(st,587.33,.37,0)
    t=axis(duration-st)
    for j,hz in enumerate([73.416,146.83,220.,293.665,369.99,440,493.88,587.33]):
        for side in [-1,1]:
            phase=TAU*hz*(1+.0028*side)*t+.14*sin(4,t)
            note=np.sin(phase)+.30*np.sin(2*phase)+.16*np.sin(3*phase)
            put(st,note*env(t,.065,2.94),.103/(1+j*.3),side*.78)
    # The picture is fixed. Put a short percussive attack on the shared event sample.
    for f in anchors:
        t=axis(.036)
        impact=f in events['hits']
        pick=(sin(152,t)+.57*sin(322,t)+.56*noise(t,2200,8700))*env(t,.0011,.007)
        put(f/30,pick,.58 if impact else .28)
    # Remove every stem for exactly 7200 samples, before the final impact.
    a,b=[round(f*SR/30) for f in events["air"]]
    stereo[a-960:a]*=np.linspace(1,0,960)[:,None]
    stereo[a:b]=0
    stereo[-25920:]*=np.linspace(1,0,25920)[:,None]
    stereo=.92*np.tanh(stereo*1.27)
    # Keep each strike audible above the sustained bed and any other ring-out.
    for frame in sorted(anchors):
        t0=frame/30
        w=np.abs(T-t0)
        onset_sample=round(t0*SR)
        peak=np.max(np.sqrt((stereo[onset_sample:onset_sample+480].reshape(-1,240,2)**2).mean((1,2))))
        a0,b1=np.searchsorted(T,[t0-.168,t0+.168])
        z=stereo[a0:b1]
        n=len(z)//240*240
        bg=np.max(np.sqrt((z[:n].reshape(-1,240,2)**2).mean((1,2))))
        reduction=min(1,(.43 if frame in events["hits"] else .54)*peak/(bg+1e-8))
        z*=np.interp(w[a0:b1],[.008,.014,.13,.168],[1,reduction,reduction,1])[:,None]
    pcm=np.int16(stereo*32767)
    a,b=[round(f*SR/30) for f in events["air"]]
    assert (b-a)==7200 and not np.any(pcm[a:b])
    wavfile.write(key+'.wav',SR,pcm)
    pk=event_peaks(stereo,[f/30 for f in anchors],tolerance_ms=15)
    data=dict(source="music/sky.flac",bpm_prompt=132,music_start_s=start/SR,source_s=len(ace)/SR,rate=SR,samples=len(T),mute_samples=[a,b],
              mute_peak=int(np.max(abs(pcm[a:b]))),events=pk)
    Path('proof/sound.json').write_text(json.dumps(data,indent=2))
    print(data,flush=True)
