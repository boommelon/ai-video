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
M=read('music.wav',2);H=94/24;E=163/24;S=H-.2
Y=np.zeros((N(9),2))
def add(t,y,g,pan=0):
 i=N(t);y=y[:len(Y)-i];Y[i:i+len(y)]+=g*y[:,None]*np.sqrt([1-pan,1+pan])
def air(t,d,g,l,h,p=0):
 x=time(d);add(t,norm(bp(rng.normal(size=len(x)),l,h))*np.sin(np.pi*x/d)**2,g,p)
def stone(t,d,g):
 for i in range(32):
  u=rng.random();y=rng.choice(['Mining','Plank','Punch']);a=fx[y][::rng.integers(1,4)];add(t+d*u*u,a[:N(.18)]*np.exp(-time(.18)[:len(a)]*24),g*(1-u),rng.uniform(-.85,.85))
fx={n:sample(n,lo,hi) for n,lo,hi in [('Mining',130,9500),('Plank',160,5000),('Metal',2100,6400),('Punch',60,2200),('Bell',1200,7500)]}
Y[:N(S)]=M[N(3.071-50/24):][:N(S)]*np.linspace(.49,.76,N(S))[:,None]
Y[N(H):N(E)]=M[N(6.715):][:N(E)-N(H)]*.77
for t in [.16,1.11]:
 add(t,fx['Plank'],.41);stone(t,.38,.15);add(t,fx['Punch'],.47)
air(.11,1.95,.25,120,1400);air(1.41,.67,.16,1300,6100,-.4)
add(50/24,fx['Metal'],.24);add(50/24,fx['Punch'],.42)
air(2.12,.85,.22,250,2300,.35);air(3.21,.58,.55,75,1100);air(3.34,.43,.25,1600,5800)
Y[N(S)-240:N(S)]*=np.linspace(1,0,240)[:,None];Y[N(S):N(H)]=0
add(H,fx['Metal'],.8);add(H,fx['Bell'],.22)
add(H+.015,fx['Plank'],.69);add(H+.015,fx['Punch'],.73)
x=time(.3);add(H+.03,np.sin(2*np.pi*(72*x-42*x*x))*np.exp(-10*x)*np.minimum(1,x*600),.94)
stone(H+.15,.58,.28);air(H+.15,1.05,.54,45,680);air(4.23,1.45,.22,740,4600,.4)
stone(5.31,1.1,.22);add(5.31,fx['Plank'],.4);air(6.29,.55,.47,100,1850,-.34)
Y[N(E)-144:N(E)]*=np.linspace(1,0,144)[:,None];Y[N(E):]=0
air(E,1.87,.029,180,940);air(7.18,.44,.059,780,5200);air(7.43,.26,.033,450,3900)
Y[N(8.3):]*=np.clip(1-time(.7)/.36,0,1)[:,None]
wavfile.write('premix.wav',R,np.tanh(Y*1.23).astype('float32'))
