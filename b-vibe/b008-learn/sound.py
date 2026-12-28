"""B008 chamber score, rubber glissandi, mechanical Foley and a very small fly."""
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
from canvas_audio import SR, axis, track

def mix(page, i, key, duration):
    rng=np.random.default_rng(8008)
    out,put=track(duration,release_samples=380)
    beats=page.evaluate('stage.events.beats')
    at={name:f/30 for name,f in beats.items()}
    fly=page.evaluate('Array.from({length:450},(_,k)=>stage.sample(k).data.fly.x)')
    tau=np.pi*2

    def phase(hz):
        return np.cumsum(hz)*tau/SR

    def air(t,lo,hi):
        v=sosfilt(butter(2,[lo,hi],fs=SR,btype='bandpass',output='sos'),rng.standard_normal(len(t)))
        return v/(v.std()+1e-9)

    def tine(a,n,g=.19,pan=0,d=.33):
        t=axis(d)
        f=440*2**((n-69)/12)
        u=tau*f*t
        b=(np.sin(u)+.32*np.sin(u*2.008)*np.exp(-t*13)+.17*np.sin(u*3.95)*np.exp(-t*25))
        put(a,b*np.minimum(1,480*t)*np.exp(-5*t/d),g,pan)

    def slide(a,d,notes,g,pan):
        t=axis(d)
        u=phase(np.interp(t,np.linspace(0,d,len(notes)),notes)*(1+.018*np.sin(86*t)))
        put(a,(np.sin(u)+.21*np.sin(2*u))*np.sin(np.pi*t/d)**1.15,g,pan)

    def tap(a,base=490,g=.26,pan=0):
        t=axis(.125)
        u=phase(base*np.exp(-22*t)+120)
        b=np.sin(u)*np.exp(-43*t)+.17*air(t,600,4100)*np.exp(-85*t)
        put(a,b,g,pan)

    def click(a):
        # Short spring followed by a quieter felt return, no white-noise blast.
        for b,f,g in [(0,1080,.28),(.064,686,.17)]:
            t=axis(.125)
            h=air(t,520,4400)*.53+np.sin(phase(f*np.exp(-32*t)+110))
            put(a+b,h*np.exp(-60*t),g,-.08)
        tine(a,50,.22,d=.19)

    # Muted bass and plucked keys in answer to the little motor.
    for j,n in enumerate([62,69,74,73,0,69,71,74,78,76,0,74,69,71,74,0,78,76,73,69,0]):
        if n:tine(.2*j,n,.15,(-1)**j*.27,.28)
        if j%2==0:
            tine(.2*j,[38,45,43,45,40,45][j//4],.18,-.06,.44)
    tap(0,371)
    tap(at['crossed'],1050,.24)
    tap(at['expose'],800,.29)
    for start,stop,vol in [(0,4.18,.067),(at['interrupt'],at['land'],.078),(at['brush'],at['nose'],.084)]:
        t=axis(stop-start)
        pan=np.interp(t+start,np.arange(450)/30,fly)/255-1
        u=phase(223+19*np.sin(24*t)+47*pan+9*np.sin(52*t))
        b=np.sin(u)+.51*np.sin(2*u)+.22*np.sin(3*u)
        put(start,b*(.74+.26*np.sin(31*t))*np.minimum(1,t*28),vol,np.clip(pan,-.94,.94))
    for name,notes,pan in [('right',[332,570,760],.36),('left',[723,476,283],-.38),('turn',[290,430,642],.28)]:
        slide(at[name]-.34,.38,notes,.112,pan)
    click(at['shutter'])
    t=axis(.414)
    put(4.29,(.18*air(t,480,2800)+np.sin(phase(103+85*t+12*np.sin(t*140))))*np.sin(np.pi*t/.414),.094,-.24)
    tap(at['print'],305,.34,-.45)
    tine(at['print'],78,.17,-.35)
    # A two-formant questioning mew.
    t=axis(.49)
    u=phase(np.interp(t,[0,.1,.24,.4,.49],[403,574,640,455,475])+9*np.sin(69*t))
    m=np.sin(u)+.52*np.sin(2*u)+.41*np.sin(3*u)*np.exp(-t*7)+.29*np.sin(4*u)*np.exp(-t*14)
    put(at['question'],m*np.sin(np.pi*t/.49)**.8,.157,.39)
    for name,n,notes in [('chin',62,[230,330,274]),('chest',66,[255,447,397]),
                          ('waist',69,[549,351,277]),('hip',74,[310,368,565])]:
        a=at[name]
        slide(a-.38,.38,notes,.137,.31)
        tine(a,n,.237,.2,.4)
        tap(a,280 if name!='hip' else 780,.253,.19)
        tine(a,n-24,.14,-.18,.47)
    tine(at['check'],81,.132,-.29,.18)
    for name,n in [('proud',74),('proud2',78),('title',81)]:
        a=at[name]
        tine(a,n,.27,.05,.52)
        tine(a,n-12,.19,-.2,.66)
        tine(a,n-24,.105,.23,.7)
    # Intentionally leave the third beat open for the intruder.
    tap(at['land'],851,.19,-.41)
    tine(at['glance'],69,.122,.31,.21)
    slide(11.91,.46,[166,234,337],.071,.0)
    t=axis(.136)
    put(at['brush'],air(t,780,4530)*np.exp(-26*t),.109,-.32)
    tap(at['brush'],407,.24,-.32)
    tap(at['nose'],1045,.243,.29)
    tine(at['wink'],86,.19,.31,.24)
    click(at['close'])
    for n in (50,62,66,69,74):tine(at['close'],n,.112,d=.33)
    wavfile.write(key+'.wav',SR,(np.tanh(out*2.15)*29500).astype('<i2'))
