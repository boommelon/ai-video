"""Shot boundaries vs local audio attack, independent of global drop detector."""
import wave,math
from array import array
from pathlib import Path
with wave.open(str(Path(__file__).parent.parent/'proof/score.wav'),'rb') as wav:
 rate=wav.getframerate()
 a=array('h',wav.readframes(wav.getnframes()))[::2]
def power(t):
 s=a[round(rate*t):round(rate*(t+.005))]
 return sum((s[i]-s[i-1])**2 for i in range(1,len(s)))/len(s)
for cue in (1.5,3.5,4.5,5.125,5.5,6.,6.375,6.75):
 top=max((power(cue+j/1000)/(1+power(cue+(j-5)/1000)),j) for j in range(-15,21))
 print('cue %7.3f s | strongest local 5ms high-frequency rise %+5.1f dB at %7.3f s | delta %+d ms'%(cue,10*math.log10(top[0]),cue+top[1]/1000,top[1]))
