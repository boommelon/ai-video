"""On Windows only. Check delivery files, sample unseen time windows, export blinded stills."""
from finish import run,loud,Path,cv2,hashlib,json,np
import sys
sys.path.insert(0,'..')
from measure import read,measure
audit={}
for f,w in [('gold_stack.mp4',1080),('wall_stack.mp4',1440),('goals.mp4',1080),('allwall.mp4',1800)]:
    name='gold' if f.startswith('gold') else 'wall'
    c=cv2.VideoCapture(f)
    a=loud('-i',f)
    assert c.get(7)==360 and c.get(5)==60 and c.get(4)==640 and c.get(3)==w
    assert -15.5<=float(a['input_i'])<=-12.5 and float(a['input_tp'])<=-1 and Path(f).stat().st_size<=3000000
    c.release()
    audio=hashlib.sha256(run('-i',f,'-vn','-c:a','copy','-f','adts','-').stdout).hexdigest()
    assert audio==json.load(open(name+'_audit.json'))[name+'_base.mp4']['audio']
    audit[f]=dict(lufs=float(a['input_i']),tp=float(a['input_tp']),audio=audio)
for p in Path('.').glob('*.mp4'):
    if (p.name in audit or p.name.startswith(('wall_', 'gold_'))) and not p.stem.endswith(('_master','_raw')):
        audit.setdefault(p.name,{}).update(sha=hashlib.sha256(p.read_bytes()).hexdigest(),size=p.stat().st_size)
Path('verify.json').write_text(json.dumps(audit,indent=2))
for mode,letter in [('base','L'),('meter','Q'),('rule','T')]:
    c=cv2.VideoCapture('wall_'+mode+'.mp4')
    for num,ids in enumerate([[0,43,78,103],[134,162,211,240],[269,287,300,349]]):
        imgs=[]
        for i in ids:
            c.set(1,i)
            ok,b=c.read();assert ok
            imgs.append(cv2.resize(b,(225,400),interpolation=cv2.INTER_AREA))
        cv2.imwrite(letter+str(num)+'.jpg',np.hstack(imgs),[1,92])
    c.release()
print('checks OK',flush=True)
if 'quick' in sys.argv:sys.exit(0)
# Reproduce the original feature code on the final 24 seconds of long captures.
import measure as mod
old=mod.decode
result={}
for k,info in json.load(open('domestic.json')).items():
    duration=info['info']['d']
    if duration<=48:continue
    def seek(p,opts):
        return mod.subprocess.check_output([mod.get_ffmpeg_exe(),'-loglevel','error','-threads','3','-ss',str(duration-24),'-i',str(p),'-t','24',*opts,'-'])
    mod.decode=seek
    result[k]=measure('tail'+k,Path(k+'.mp4'))
    result[k]['start']=duration-24
    print(k,result[k]['sec'],flush=True)
Path('tails.json').write_text(json.dumps(result))
