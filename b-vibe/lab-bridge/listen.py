"""Check the two solo endings against their note frequencies in decoded AAC."""
from pathlib import Path
import av, numpy as np, json
def read(k):
    with av.open("out/"+k+".mp4") as v:
        return np.column_stack([p.to_ndarray() for p in v.decode(audio=0)]).mean(0)
def peaks(k,t):
    data=read(k)[round(t*48000):round(t*48000)+7680].astype(float)
    a=abs(np.fft.rfft(data*np.hanning(len(data)),n=48000))
    return dict(peak_Hz=180+int(a[180:850].argmax()),db_587_over_330=round(float(20*np.log10(a[584:591].max()/a[327:334].max())),1))
stats={k:{t:peaks(k,t) for t in [7.03,7.63]} for k in ['porch','alpine']}
print(stats)
Path('out/pitch.json').write_text(json.dumps(stats,indent=2))
