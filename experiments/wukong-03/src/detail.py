import cv2,numpy as np
a=cv2.VideoCapture('raw/raw_s2.mp4');f=[]
for i in range(84):
 ok,b=a.read()
 if i>=68:f.append(cv2.resize(b,(135,240),interpolation=cv2.INTER_AREA))
cv2.imwrite('proof/s22.jpg',np.vstack([np.hstack(f[i:i+4]) for i in range(0,16,4)]))
