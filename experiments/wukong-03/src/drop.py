import subprocess,glob,numpy as np,cv2
from scipy import signal
f=r'E:\tools\video-ops\b_vibe_top_yt\_ffbin\ffmpeg.exe'
x=np.frombuffer(subprocess.check_output([f,'-v','error','-i',glob.glob('jrock_candidates/02*.mp3')[0],'-t','32','-ar','48000','-ac','2','-f','f32le','-']),np.float32).reshape(-1,2)
def env(y,l,h):
 z=signal.sosfilt(signal.butter(3,[l,h],fs=48000,btype='bandpass',output='sos'),y)
 return np.mean(z.reshape(-1,48)**2,1)
a=np.array([env(x.mean(1),35,135),env(x.mean(1),250,3200),env(x[:,0]-x[:,1],300,4000),env(x.mean(1),5200,13000)])
np.save('env.npy',a)
def db(y):return np.round(10*np.log10(y+1e-10)).astype(int)
for i in range(23600,27300,100):print(i,*db(a[:,i:i+100].mean(1)))
c=cv2.VideoCapture('raw/raw_s2.mp4');c.set(1,77);imgs=[]
for i in range(77,93):
 ok,b=c.read();imgs.append(cv2.resize(b,(153,272),interpolation=cv2.INTER_AREA))
cv2.imwrite('proof/ring.jpg',np.vstack([np.hstack(imgs[i:i+4]) for i in range(0,16,4)]))
