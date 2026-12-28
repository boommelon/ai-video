"""Run from the PC project directory. Views and final frames share the same drawing code."""
import os,sys,subprocess,hashlib
from pathlib import Path
import cv2
import numpy as np
import skia
from actors import *
from street import street
from ink_visibility import InkAudit,Layer
from timeline_guard import TimelineGuard

cv2.setNumThreads(2)
WID,HEI=1080,1920
B=(WID,HEI)
FF=os.environ['FFMPEG']
def dump(file,data): Path(file).write_text(json.dumps(data,indent=2,ensure_ascii=False),'utf8')
def alpha(im): return np.asarray(im)[:,:,3].copy()
def camera(p):
    x,y,z=p.cam
    if p.f>=23:
        y=max(y,p.tagy+30*p.scale-274/z)
        x=min(x,p.dx+252/z-25*p.scale)
    return x,y,z

def ink(p,cam,surface,trace):
    x,y,z=cam
    c=surface.getCanvas()
    audited=[]
    for name,func,dx,dy,r in [('base',glyph,p.dx,p.tagy,300),
                              ('stud',stud,p.tx,p.ty,90)]:
        cx=(270+(dx-x)*z)*2
        cy=(480+(dy-y)*z)*2
        left,top=round(cx)-r,round(cy)-r
        tmp=sk.Surface(r*2,r*2)
        tc=tmp.getCanvas()
        tc.clear(sk.ColorTRANSPARENT)
        with local(tc,cx-left,cy-top,p.scale*z*2*p.turn,0,p.scale*z*2):
            func(tc)
        obj=tmp.makeImageSnapshot()
        c.drawImage(obj,left,top)
        if trace:
            mask=alpha(obj)
            assert not (mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any())
            audited.append(Layer(name,mask,left,top,protect=True))
    return audited

def image(f,trace=None):
    p=state(f)
    cam=camera(p)
    x,y,z=cam
    surface=sk.Surface(*B)
    c=surface.getCanvas()
    c.clear(rgb('8bd7e7'))
    def setup(canvas):
        canvas.scale(2,2)
        canvas.translate(270,480)
        canvas.scale(z,z)
        canvas.translate(-x,-y)
    c.save()
    setup(c)
    street(c,p.t)
    oval(c,p.dx,848,p.scale*(124-45*p.flight),14*p.scale,'375e4457')
    oval(c,p.dx,846,p.scale*(72-35*p.flight),8*p.scale,'275a3651')
    if f>=RETURN: oval(c,p.cx,847,64*e(f,RETURN,HOME),10,'265e4457')
    puppy(c,p)
    with local(c,p.dx,p.tagy,p.scale*p.turn,0,p.scale):
        string(c,p)
        if f<23:heart(c,0,0,18,'e4a454',0)
    c.restore()
    layers=ink(p,cam,surface,trace) if f>=23 else []
    fore=sk.Surface(*B)
    fc=fore.getCanvas()
    fc.clear(sk.ColorTRANSPARENT)
    setup(fc)
    kitten(fc,p)
    accents(fc,p)
    cover=fore.makeImageSnapshot()
    c.drawImage(cover,0,0)
    if trace:
        layers.append(Layer('kitten_and_fx',alpha(cover)))
        trace.add(f,layers,expected=['base','stud'] if f>=23 else [])
    img=surface.makeImageSnapshot()
    return cv2.cvtColor(np.asarray(img),cv2.COLOR_BGRA2RGB if img.colorType()==sk.kBGRA_8888_ColorType else cv2.COLOR_RGBA2RGB)

def sheet(seq,src,name,cols=4,width=360):
    h=width*16//9
    page=np.full((((len(seq)+cols-1)//cols)*(h+29),width*cols,3),24,'uint8')
    for k,f in enumerate(seq):
        x,y=k%cols*width,k//cols*(h+29)
        page[y:y+h,x:x+width]=cv2.resize(src(f),(width,h),interpolation=cv2.INTER_AREA)
        cv2.putText(page,f'{f:03d}    {f/FPS:05.2f} s',(x+13,y+h+21),cv2.FONT_HERSHEY_SIMPLEX,.55,(231,230,221),1,cv2.LINE_AA)
    assert cv2.imwrite(name,cv2.cvtColor(page,cv2.COLOR_RGB2BGR),[cv2.IMWRITE_JPEG_QUALITY,94])

def proof():
    q=InkAudit(B,safe=(0,0,918,1536))
    seq=[0,10,24,41,54,68,80,100,119,145,191,202,209,215,241,264,281,296,320,352,366,394,417,458]
    for i in range(2):
        sheet(seq[12*i:12*(i+1)],lambda f:image(f,q),f'p{i}.jpg',4,306)
    dump('sample_check.json',q.report())
    print(q.report()['objects'])
    assert np.array_equal(image(68),image(68))

class Collect:
    def add(self,f,layers,expected):
        self.layers=layers
        self.expected=expected

def work(f):
    trace=Collect()
    out=image(f,trace)
    return f,out,trace.layers,trace.expected

def batch(seq):
    # A bounded queue avoids buffering the whole movie in RAM.
    from concurrent.futures import ProcessPoolExecutor
    from collections import deque
    with ProcessPoolExecutor(4) as pool:
        q=deque()
        for f in seq:
            q.append(pool.submit(work,f))
            if len(q)>=7:yield q.popleft().result()
        while q:yield q.popleft().result()

def spot():
    q=InkAudit(B,safe=(0,0,918,1536))
    seq=[0,10,24,41,54,68,80,100,119,145,191,202,209,215,241,264,281,296,320,352,366,394,417,458]
    for i in range(2):
        frames={}
        for f,im,layers,required in batch(seq[i*12:i*12+12]):
            frames[f]=im
            q.add(f,layers,expected=required)
        sheet(list(frames),lambda f:frames[f],f'v{i}.jpg',4,270)
    print(q.report(),flush=True)
    dump('v.json',q.report())

def movie():
    guard=TimelineGuard(fps=FPS)
    check=InkAudit(B,safe=(0,0,918,1536))
    cmd=[FF,'-y','-nostdin','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r','30','-i','pipe:0',
         '-i','mix.wav','-map','0:v','-map','1:a','-c:v','libx264','-preset','fast','-crf','15','-pix_fmt','yuv420p',
         '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-vf','scale=out_color_matrix=bt709',
         '-c:a','aac','-b:a','224k','-movflags','+faststart','master.mp4']
    encoder=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for f,pose,layers,expected in batch(range(N)):
        check.add(f,layers,expected=expected)
        guard.record(f/FPS,'procedural',f/FPS)
        encoder.stdin.write(pose.tobytes())
        if f%60==0:print(f,flush=True)
    encoder.stdin.close()
    if encoder.wait(): raise RuntimeError('encode failed')
    dump('ink.json',check.report())
    dump('timeline.json',guard.assert_valid())
    guard.save_trace('trace.json')
    print(check.report()['objects'],flush=True)

def export():
    def run(*args):
        subprocess.run([FF,'-y','-nostdin','-loglevel','error',*args],check=True)
    # Encode preview & review MP3 directly from lossless mix.wav to avoid AAC->AAC true-peak overshoot.
    run('-i','master.mp4','-i','mix.wav','-map','0:v:0','-map','1:a:0',
        '-vf','scale=540:960:flags=lanczos','-c:v','libx264','-preset','slow','-crf','20',
        '-maxrate','1140k','-bufsize','1500k','-c:a','aac','-b:a','160k',
        '-movflags','+faststart','preview.mp4')
    run('-i','mix.wav','-vn','-c:a','libmp3lame','-b:a','192k','audio.mp3')
    assert Path('preview.mp4').stat().st_size<=3000000
    cap=cv2.VideoCapture('master.mp4')
    assert cap.isOpened() and int(cap.get(cv2.CAP_PROP_FRAME_COUNT))==N
    i=-1
    def fetch(f):
        nonlocal i
        while i<f:
            assert cap.grab()
            i+=1
        ok,im=cap.retrieve()
        assert ok
        return cv2.cvtColor(im,cv2.COLOR_BGR2RGB)
    for j,seq in enumerate(([0,10,29,44,57,69,79,97,122,149,175,191],[202,209,215,244,275,297,323,352,366,391,422,467])):
        sheet(seq,fetch,f'sheet_{j+1}.jpg',4,432)
    cap.release()
    dump('checksums.json',{n:hashlib.sha256(Path(n).read_bytes()).hexdigest() for n in
                           ['master.mp4','preview.mp4','audio.mp3','sheet_1.jpg','sheet_2.jpg']})
if __name__=='__main__':
    for mode in sys.argv[1:]: {'proof':proof,'spot':spot,'movie':movie,'export':export}[mode]()

