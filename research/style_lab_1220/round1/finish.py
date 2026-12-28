"""Mux and verify short excerpts on Windows. Keep music invariant within a trio."""
import json,subprocess,sys,hashlib,re
import numpy as np,cv2
from imageio_ffmpeg import get_ffmpeg_exe
from pathlib import Path
from PIL import Image
ff=get_ffmpeg_exe()
def run(*args):
    p=subprocess.run([ff,'-nostdin','-hide_banner','-y','-threads','3',*map(str,args)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if p.returncode:raise RuntimeError(p.stderr[-900:])
    return p
def loud(*args):
    s=run(*args,'-vn','-af','loudnorm=I=-14:TP=-2.2:LRA=9:print_format=json','-f','null','-').stderr.decode(errors='replace')
    return json.loads(re.search(r'{\s*"input_i".*?}',s,re.S)[0])
def clip(k):
    variant=k
    extra=k in ("meter","rule")
    if extra:k="wall"
    P=json.load(open('plan.json'))[k]
    a='E:/tools/'+('b004_comic_render/b004_v4_master_audio.wav' if k=='wall' else 'b003_render/b003_master_audio_v2.wav')
    start=P['first']/60
    mix=k+'.m4a'
    pre=['-ss',start,'-t',6,'-i',a]
    m=loud(*pre)
    filt='loudnorm=I=-14:TP=-2.2:LRA=9:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:measured_thresh={input_thresh}:offset={target_offset}:linear=true'.format(**m)
    run(*pre,'-af',filt,'-ar','48000','-t',6,'-c:a','aac','-b:a','160k',mix)
    run('-i',mix,'-ac','1','-ar','24000','-b:a','64k',k+'.mp3')
    checks={}
    order=[variant] if extra else ['fast','base','slow']
    for tag in order:
        name=k+'_'+tag
        raw=name+'_raw.mp4'
        master=name+'_master.mp4'
        preview=name+'.mp4'
        run('-i',raw,'-i',mix,'-map','0:v','-map','1:a','-c','copy','-movflags','+faststart',master)
        run('-i',master,'-vf','scale=540:960:flags=lanczos','-threads',3,'-c:v','libx264','-preset','veryfast','-crf',18 if k=='wall' else 17,'-maxrate','1650k' if k=='wall' else '2750k','-bufsize','1800k','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',preview)
        for f in [master,preview]:
            d=loud('-i',f)
            cap=cv2.VideoCapture(f)
            n,w,h,fps=[int(cap.get(i)) for i in (7,3,4,5)]
            cap.release()
            head=Path(f).open('rb').read(65536)
            size=Path(f).stat().st_size
            sha=hashlib.sha256(run('-i',f,'-vn','-c:a','copy','-f','adts','-').stdout).hexdigest()
            l,tp=float(d['input_i']),float(d['input_tp'])
            checks[f]=dict(lufs=l,tp=tp,frames=n,width=w,height=h,fps=fps,bytes=size,audio=sha)
            print(f,n,w,h,size,l,tp,flush=True)
            assert n==360 and fps==60 and w*16==9*h and b'moov' in head and -15.5<=l<=-12.5 and tp<=-1
            assert (w==1080 if f==master else size<3000000)
    assert len({m['audio'] for m in checks.values()})==1
    stem=variant if extra else k
    Path(stem+'_audit.json').write_text(json.dumps(checks,indent=2))
    times=[44,163,222,302] if k=='wall' else [56,119,180,288]
    imgs=[]
    for tag in order:
        cap=cv2.VideoCapture(k+'_'+tag+'.mp4')
        row=[]
        for i in times:
            cap.set(1,i)
            ok,pic=cap.read();assert ok
            row.append(cv2.resize(pic,(225,400),interpolation=cv2.INTER_AREA))
        imgs.append(np.hstack(row))
        cap.release()
    cv2.imwrite(stem+'.jpg',np.vstack(imgs),[1,88])
    scores={}
    for suffix in ['_master','']:
        def sample(tag):
            b=run('-i',k+'_'+tag+suffix+'.mp4','-an','-vf','scale=270:480:flags=area','-pix_fmt','rgb24','-f','rawvideo','-').stdout
            return np.frombuffer(b,np.uint8).reshape(360,480,270,3)
        base=sample('base')
        avg={}
        for tag in ([variant] if extra else ['fast','slow']):
            v=sample(tag)
            changes=[]
            for i in range(len(v)):
                d=cv2.absdiff(v[i],base[i]).mean(axis=2)
                changes.append([float(d.mean()),float((d>16).mean()),float((d[325:385,20:232]>16).mean())])
            avg[tag]=np.array(changes).round(6).tolist()
            del v
        scores[suffix or 'preview']=avg
        del base
    Path(stem+'_diff.json').write_text(json.dumps(scores))
if __name__=="__main__":
    for k in sys.argv[1:]:clip(k)
