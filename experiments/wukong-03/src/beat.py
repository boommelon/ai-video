from scipy.io import wavfile
from scipy import signal
import numpy as np
r,x=wavfile.read('music.wav');x=x.mean(1)
for lo,hi in [(35,150),(150,5000)]:
 y=signal.sosfilt(signal.butter(3,[lo,hi],fs=r,btype='bandpass',output='sos'),x)
 e=np.sqrt(np.mean(y.reshape(-1,240)**2,1));a=np.convolve(e,np.ones(6)/6,'same');v=a-np.roll(a,9)
 for t,u in [(2.6,3.2),(6.6,8.0),(10.8,12.2)]:
  i=np.argmax(v[int(t*200):int(u*200)])+int(t*200);print(lo,i/200,round(v[i],3),e[i-9:i+1].round(2))
