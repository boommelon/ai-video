from finish import loud,run
import json,cv2,hashlib,sys,numpy as np,wave
from pathlib import Path
SR=48000
def export(k,x,frames,fps=60):
    s=k+'.wav'
    x=np.asarray(x[:round(frames*SR/fps)])
    with wave.open(s,'wb') as wav:
        wav.setparams((x.ndim,2,SR,0,'NONE',''))
        wav.writeframes((x*29000/max(1e-7,abs(x).max())).astype('<i2').tobytes())
    m=loud('-i',s)
    filt='loudnorm=I=-14:TP=-2.9:LRA=9:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:measured_thresh={input_thresh}:offset={target_offset}:linear=true'.format(**m)
    run('-i',s,'-af',filt+',volume=-0.9dB','-ar','48000','-c:a','aac','-b:a','192k',k+'.m4a')
    pre=k+'.mp4';master=k+'_master.mp4'
    run('-i',k+'_raw.mp4','-i',k+'.m4a','-c','copy','-movflags','+faststart',master)
    rate=min(2700,int(19900*fps/frames))
    run('-i',master,'-vf','scale=540:960:flags=lanczos','-c:v','libx264','-preset','fast','-threads',4,'-crf','17','-maxrate',str(rate)+'k','-bufsize',str(rate)+'k','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',pre)
    run('-i',pre,'-vn','-ar',24000,'-ac',1,'-b:a','80k',k+'.mp3')
    checks={}
    for f in (master,pre):
        d=loud('-i',f)
        cap=cv2.VideoCapture(f)
        n,w,h,r=[int(cap.get(i)) for i in (7,3,4,5)]
        cap.release()
        head=Path(f).open('rb').read(65536)
        size=Path(f).stat().st_size
        sha=hashlib.sha256(run('-i',f,'-vn','-c:a','copy','-f','adts','-').stdout).hexdigest()
        l,tp=float(d['input_i']),float(d['input_tp'])
        checks[f]=dict(lufs=l,tp=tp,frames=n,width=w,height=h,fps=r,bytes=size,audio=sha,sha256=hashlib.sha256(Path(f).read_bytes()).hexdigest())
        print(f,n,w,h,size,l,tp,flush=True)
        assert n==frames and r==fps and w*16==9*h and b'moov' in head and -15.5<=l<=-12.5 and tp<=-1
        assert (w==1080 if f==master else size<3000000)
    assert len({m['audio'] for m in checks.values()})==1
    Path(k+'_audit.json').write_text(json.dumps(checks,indent=2))
