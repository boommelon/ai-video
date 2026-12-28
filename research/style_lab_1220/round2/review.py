import numpy as np,cv2,json,sys
from pathlib import Path as P
from finish import run
sys.path.insert(0,'..')
from measure import measure
files=['plain','ball','crack','pause','linear','together','coda']
d={}
def load(k):
    cap=cv2.VideoCapture(k+'_master.mp4')
    a=[]
    while True:
        ok,b=cap.read()
        if not ok: break
        a.append(cv2.resize(b,(270,480),interpolation=cv2.INTER_AREA))
    cap.release()
    return np.array(a)
for k in files:
    scenes=([25,254,287,295,303,318] if files.index(k)<4 else [22,236,510,532,551,592])
    frames=load(k)
    print(k,len(frames),flush=True)
    cv2.imwrite(k+'_proof.jpg',np.hstack(frames[scenes]),[1,91])
    d[k]=measure(k+'_mini',P(k+'_master.mp4'))
    if k=='plain':base=frames
    if k=='ball':
        diff=np.mean(np.abs(base.astype(np.int16)-frames),axis=-1)>16
        print('score / all',diff[:,325:385,20:232].sum(),diff.sum(),flush=True)
        d[k]['scoreDiff']=int(diff[:,325:385,20:232].sum())
        d[k]['totalDiff']=int(diff.sum())
        del base
    if k=='coda':
        out=np.hstack(frames[[0,36,121,236,499,525,545,551,589,617]].reshape(2,5,480,270,3).transpose(1,0,2,3,4).reshape(5,960,270,3))
        cv2.imwrite('sheet.jpg',out,[1,94])
        cv2.imwrite('cover.jpg',frames[525],[1,94])
    del frames
P('proof.json').write_text(json.dumps(d))
