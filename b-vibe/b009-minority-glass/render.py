"""Run on the rendering workstation. The Windows base directory is a copy of the Canvas modules listed in docs/TECH_TOOLS.md."""
import base64, io, json, sys
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent
LIB=ROOT.parent.parent/'_lib'
if not LIB.is_dir():
    LIB=ROOT/'base'
sys.path.insert(0,str(LIB))
from canvas_render import Batch,snap
from canvas_delivery import require,run,verify
KEY='minority'
marks=[0,16,26,39,51,147,161,169,187,195,268,278,292,388,399,411,492,502,510,595]
def source():
    seed=json.loads(Path('proof/sim_verify.json').read_text())['seed']
    return 'const SEED='+json.dumps(seed)+';\n'+'\n;\n'.join(p.read_text('utf-8') for p in (LIB/'canvas_stage.js',Path('sim.js'),Path('draw.js')))
def event_list(page):
    if page:
        data=page.evaluate('stage.events')
        Path('proof/events.json').write_text(json.dumps(data,indent=2))
        return data
    return json.loads(Path('proof/events.json').read_text())
def anchors(page,i):
    e=event_list(page)
    return sorted(f/30 for f in e['anchors'])
def mix(page,i,key,duration):
    import sound
    sound.mix(event_list(page),key,duration)
class Film(Batch):
    def movie(self,page,i):
        rows=super().movie(page,i)
        limits=page.evaluate('bounds')
        require(limits[0]>=28 and limits[1]>=56 and limits[2]<=456 and limits[3]<=768,'unsafe composite')
        Path('proof/text_bounds.json').write_text(json.dumps(dict(frames=630,extents=limits,canvas=self.size)))
        return rows
batch=Film([KEY],[KEY],[630],lambda i:[f/30 for f in marks],[-1],mix,anchors,source,budget=18200)
def proof():
    with batch.scene(2) as p:
        event_list(p)
        page=Image.new('RGB',(5*276,4*486),'#263045')
        for n,f in enumerate(marks):
            img=Image.open(io.BytesIO(snap(p,0,f/30)))
            if f in (0,26,51,147,169,187,278,399,492,502,510,595): img.resize((540,960),Image.Resampling.LANCZOS).save(f'proof/frame_{f}.jpg',quality=92)
            page.paste(img.resize((270,480),Image.Resampling.LANCZOS),(n%5*276+3,n//5*486+3))
        import numpy as np
        thumbnails=[page.crop((n%5*276+3,n//5*486+3,n%5*276+273,n//5*486+483)).resize((160,284)).convert('L') for n in range(len(marks))]
        a=np.array([np.array(im,dtype=float) for im in thumbnails])/255
        g=abs(np.diff(a,axis=1)[:,:,:-1])+abs(np.diff(a,axis=2)[:,:-1,:])
        print('proof edge estimate',g[:,:,136:].mean(),g[:,227:,:].mean())
        page.save('proof/minority_sheet.jpg',quality=90,subsampling=0)
        data=p.evaluate("""()=>{cover();return cv.toDataURL('image/jpeg',.98).split(',')[1]}""")
        Path('out/minority.jpg').write_bytes(base64.b64decode(data))
        print('proof text extents',p.evaluate('bounds'))
def finish():
    run('-i','out/minority_master.mp4','-vn','-ar',48000,'-ac',2,'-b:a','224k','out/minority.mp3')
def check():
    require(Path('out/minority_master.mp4').is_file(),'master required')
    rows=verify(KEY,630,30,anchors(None,0))
    for key,row in rows.items():
        print(key,row['lufs'],row['tp'],row['bytes'],row['frames'],row['peaks'])
        require(all(abs(pk['offset_ms'])<=15 for pk in row['peaks']),'peak beyond 15ms')
    areas=json.loads(Path('proof/text_bounds.json').read_text())
    left,top,right,bottom=areas['extents']
    require(areas['frames']==630 and areas['canvas']==[540,960] and left>=28 and top>=56 and right<=456 and bottom<=768,'invalid full render extents')
    e=event_list(None)
    require(e['hits']==[162,285,405,503] and len(set(e['anchors']))==26,'wrong edit or missing event')
    import numpy as np
    from canvas_delivery import event_peaks
    a,b=[round(f*1600) for f in e['air']]
    require(b-a==7200 and b==503*1600,'invalid breath stop timing')
    meta=json.loads(Path('proof/sound.json').read_text())
    require(meta['mute_samples']==[a,b] and meta['mute_peak']==0 and meta['samples']==1008000,'wrong source mute')
    for name in ('out/minority.mp4','out/minority.mp3'):
        data=run('-i',name,'-vn','-f','f32le','-').stdout
        pcm=np.frombuffer(data,'<f4').reshape(-1,2)
        require(1008000<=len(pcm)<1009024,'audio duration / sample rate / channels')
        peaks=event_peaks(pcm,anchors(None,0),15)
        rms=float(np.mean(pcm[a:b].astype(float)**2))**.5
        print(name,'mute rms dBFS',20*np.log10(max(1e-10,rms)), 'peak offset ms',max(abs(p['offset_ms']) for p in peaks))
    require(Image.open('out/minority.jpg').size==(1080,1920),'cover size')
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='proof': proof()
    elif mode=='verify':check()
    elif mode in ['movie','resume']:
        # Movie uses the same safe-zone assertions on every frame.
        batch.main() if mode=="movie" else batch.resume([KEY])
        finish()
    elif mode=='mix':
        mix(None,0,KEY,21)
        batch.finish(KEY,630,30,batch.marks(0))
        finish()
    else: raise SystemExit('expected proof, movie, resume, mix, verify')
