import cv2,numpy as np
for i,k in enumerate(['pause']):
 def panel(idx):return np.hstack([cv2.resize(cv2.imread(k+str(f)+'.jpg'),(243,432)) for f in idx])
 cv2.imwrite('2a.jpg',panel([24,151,231,270,287]))
 cv2.imwrite('2b.jpg',panel([287,294,301,317,342]))
