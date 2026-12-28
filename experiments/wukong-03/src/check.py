from finish import *
a=get(3)[0]
a=cv2.resize(a,(1080,1920))
grid([cv2.resize(impact(a,i),(270,480),interpolation=cv2.INTER_AREA) for i in range(3)],3,'test')
