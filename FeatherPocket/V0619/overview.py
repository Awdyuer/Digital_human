import cv2 as cv,numpy as np
from pathlib import Path
file=Path('C:/Users/24968/Downloads/带货精灵_1797929359126.mp4')
c=cv.VideoCapture(str(file));n=int(c.get(7));fps=c.get(5);print(n,fps,c.get(3),c.get(4))
a=[]
for i in np.linspace(0,n-1,12).astype(int):
 c.set(1,i);_,im=c.read();b=cv.resize(im,(155,276));cv.putText(b,str(round(i/fps,2)),(4,264),0,.5,(0,255,255));a.append(b)
cv.imwrite('overview.jpg',np.vstack([np.hstack(a[:6]),np.hstack(a[6:])]))
