"""Run on Windows in the media staging directory. No source file changes."""
import json,os,subprocess,sys,hashlib
from pathlib import Path
import numpy as np
import cv2
from imageio_ffmpeg import get_ffmpeg_exe
FPS=24
def decode(p,opts):
    return subprocess.check_output([get_ffmpeg_exe(),'-loglevel','error','-threads','3','-i',str(p),'-t','24',*opts,'-'],stderr=subprocess.PIPE)
def read(p):
    meta=cv2.VideoCapture(str(p))
    w,h=[int(meta.get(i)) for i in [3,4]]
    meta.release()
    x,y= (192,round(192*h/w)) if w>=h else (round(192*w/h),192)
    rgb=np.frombuffer(decode(p,['-vf',f'fps={FPS},scale={x}:{y}:flags=area','-pix_fmt','rgb24','-f','rawvideo']),np.uint8).reshape(-1,y,x,3)
    try: sound=np.frombuffer(decode(p,['-vn','-ar','12000','-ac','1','-f','f32le']),'<f4')
    except subprocess.CalledProcessError: sound=np.array([])
    return rgb,sound,w,h
def measure(k,p):
    rgb,s,w,h=read(p)
    n=len(rgb)
    assert n>=48
    d=np.abs(np.diff(rgb.astype('int16'),axis=0)).mean(axis=3,dtype='f')/255
    motion=d.mean((1,2))
    # Effective fractional area participating in change, weighted by change magnitude.
    area=motion**2/np.maximum((d*d).mean((1,2)),1e-10)
    # RGB chord length / RGB path length. Use 1/8 s steps to suppress codec jitter.
    step=3
    def dist(a,b):
        return np.abs(a.astype('int16')-b).mean((1,2,3))
    ds=dist(rgb[step:],rgb[:-step])
    path=sum(ds[j:j+n-FPS] for j in range(0,FPS,step))
    chord=dist(rgb[FPS:],rgb[:-FPS])
    # Anchors for comparing movement and audio. Frame i to i+1 paired to centered FFT.
    f=[]
    if len(s)>0 and np.max(np.abs(s))>0.0001:
        seg=np.lib.stride_tricks.sliding_window_view(np.pad(s,(256,256)),512)[::500][:n]
        spec=np.log1p(10*np.abs(np.fft.rfft(seg*np.hanning(512))))
        f=np.maximum(0,np.diff(spec,axis=0)).mean(axis=1).round(5).tolist()
    peaks=np.argsort(motion)[::-1]
    t=int(peaks[0])+1
    picks=[0,n//4,n//2,n*3//4,n-1]
    strip=np.hstack([rgb[i] for i in picks])
    cv2.imwrite(k+'.jpg',strip[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,80])
    return dict(dim=[w,h],bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
        sec=round(n/FPS,3),frames=picks,peak=t,area=float(np.average(area,weights=motion)),
        net=float(chord.sum()/path.sum()),motion=motion.round(7).tolist(),flux=f)
if __name__=='__main__':
    out=Path('traces.json')
    records=json.loads(out.read_text()) if out.exists() else {}
    for r in json.load(open('sources.json',encoding='utf8')):
        k=r['id']
        p=Path(r['path'])
        if not p.exists() or (k in records and records[k]['bytes']==p.stat().st_size): continue
        try:
            records[k]=measure(k,p)
            out.write_text(json.dumps(records,allow_nan=False))
            print(k,records[k]['sec'],flush=True)
        except Exception as e:
            print(k,str(e)[:80],getattr(e,'stderr',b'')[:150])
