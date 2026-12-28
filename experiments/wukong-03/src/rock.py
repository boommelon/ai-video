import numpy as np,subprocess,glob
from scipy.io import wavfile
from scipy import signal
ff=r'E:\tools\video-ops\b_vibe_top_yt\_ffbin\ffmpeg.exe'
R=48000
def N(t):return round(t*R)
def time(t):return np.arange(N(t))/R
def read(f,c=1):
 return np.frombuffer(subprocess.check_output([ff,'-v','error','-i',f,'-ac',str(c),'-ar','48000','-f','f32le','-']),np.float32).reshape(-1,c).squeeze()
def bp(y,l,h):return signal.sosfilt(signal.butter(3,[l,h],fs=R,btype='bandpass',output='sos'),y)
rng=np.random.default_rng(321)
def norm(y):return y/(np.max(abs(y))+1e-8)
def sample(n,lo,hi):
 y=bp(read(glob.glob('impact'+n+'*.ogg')[0]),lo,hi);return norm(y[np.argmax(abs(y)>.07*np.max(abs(y))):])
M=read(glob.glob('jrock_candidates/02*.mp3')[0],2);H=4.;E=165/24;D=25.044
Y=np.zeros((N(9.25),2))
def add(t,y,g,pan=0):
 i=N(t);y=y[:len(Y)-i];Y[i:i+len(y)]+=g*y[:,None]*np.sqrt([1-pan,1+pan])
def air(t,d,g,l,h,p=0):
 x=time(d);add(t,norm(bp(rng.normal(size=len(x)),l,h))*np.sin(np.pi*x/d)**2,g,p)
def stone(t,d,g):
 for i in range(32):
  u=rng.random();y=rng.choice(['Mining','Plank','Punch']);a=fx[y][::rng.integers(1,4)];add(t+d*u*u,a[:N(.18)]*np.exp(-time(.18)[:len(a)]*24),g*(1-u),rng.uniform(-.85,.85))
fx={n:sample(n,lo,hi) for n,lo,hi in [('Mining',130,9500),('Plank',160,5000),('Metal',2100,6400),('Punch',60,2200),('Bell',1200,7500)]}
for t in [.15,.89]:
 add(t,fx['Plank'],.21);stone(t,.3,.08);add(t,fx['Punch'],.28)
air(.15,1.85,.14,150,1800);air(1.44,.62,.10,1500,5100,-.4)
add(50/24,fx['Metal'],.15);add(50/24,fx['Punch'],.27)
air(2.13,.8,.13,250,2350,.35);air(3.37,.64,.34,90,1250);air(3.58,.42,.21,1300,5700)
add(H,fx['Metal'],.61);add(H,fx['Bell'],.13)
add(H+.015,fx['Plank'],.40);add(H+.015,fx['Punch'],.53)
x=time(.3);add(H+.03,np.sin(2*np.pi*(67*x-38*x*x))*np.exp(-10*x)*np.minimum(1,x*600),.70)
stone(H+.15,.57,.16);air(H+.15,1.01,.24,50,680);air(4.31,1.49,.14,740,4600,.4)
stone(5.87,.84,.13);add(5.91,fx['Plank'],.27);air(6.46,.46,.29,110,1850,-.3)
Y[N(E)-96:N(E)]*=np.linspace(1,0,96)[:,None];Y[N(E):]=0
B=M[N(D)-N(H):N(D)-N(H)+N(E)].astype(float)
B[:144]*=np.linspace(0,1,144)[:,None]
B[N(H)-5760:N(H)]*=10**(-3*np.linspace(0,1,5760)[:,None]/20)
B[-72:]*=np.linspace(1,0,72)[:,None]
for c in range(2):
 z=bp(B[-N(.24):,c],3600,14500)
 ir=rng.normal(size=N(.25))*np.exp(-time(.25)*18)
 tail=signal.fftconvolve(z,ir)[len(z):len(z)+N(.25)]
 Y[N(E):N(E)+len(tail),c]=.14*norm(tail)*np.linspace(1,0,len(tail))
air(E,1.71,.026,180,940);air(7.48,.70,.064,750,5500);air(7.94,.32,.041,460,3900)
Y[N(8.6):]=0
def rms(x):return 20*np.log10(np.mean(x**2)**.5)
import json
stats={'source_drop_s':D,'hit_s':H,'S4_s':E,'start_s':D-H,'drop_sample':N(H)}
for name,t,u in [('rise',0,H),('drop',H,E)]:
 i,j=N(t),N(u)
 stats[name]={'music_rms_dBFS':rms(B[i:j]),'fx_rms_dBFS':rms(Y[i:j])}
json.dump(stats,open('proof/short_mix.json','w'),indent=2)
Y[:N(E)]+=B
wavfile.write('rockmix.wav',R,Y.astype('float32'))
