"""Extract frames from the exported A/B previews for the comparison player."""
import cv2
import numpy as np
from pathlib import Path
shots=[]
for key,opening,rep in [('learn',36,213),('chime',12,102),('hold',64,141)]:
    cap=cv2.VideoCapture(f'out/{key}.mp4')
    for idx in [opening,rep]:
        cap.set(cv2.CAP_PROP_POS_FRAMES,idx)
        ok,p=cap.read()
        assert ok
        if idx==opening:
            cv2.imwrite('out/'+key+'_start.jpg',cv2.resize(p,(270,480),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,86])
        else:shots.append(cv2.resize(p,(324,576),interpolation=cv2.INTER_AREA))
    cap.release()
gap=np.full((576,9,3),26,np.uint8)
cv2.imwrite('out/three.jpg',np.hstack([shots[0],gap,shots[1],gap,shots[2]]),[cv2.IMWRITE_JPEG_QUALITY,94])
