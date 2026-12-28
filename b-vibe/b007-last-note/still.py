import cv2 as cv,numpy as np
cap=cv.VideoCapture('coda_master.mp4')
p=[]
for i in range(684):
    ok,a=cap.read()
    assert ok
    if i in (0,36,121,236,499,525,545,551,589,617):
        p.append(cv.resize(a,(270,480),interpolation=cv.INTER_AREA))
    if i==525:cv.imwrite('cover.jpg',a,[1,96])
cv.imwrite('sheet.jpg',np.vstack([np.hstack(p[:5]),np.hstack(p[5:])]),[1,92])
