import numpy as np,cv2 as cv,sys
from pathlib import Path
import re
def crops(rate):
 cap=cv.VideoCapture(f'results/shoe{rate}.mp4')
 out=[];i=0
 times=[.52,1.72,4.12,5.92,7.7,9.54,12.7,14.32,16.6,17.84,19.86,21.22]
 for t,j,start,offset in zip(times,[9,9,14,14,12,12,7,7,18,18,16,16],[0,0,87,87,168,168,299,299,390,390,472,472],[0,0,12,12,34,34,94,94,69,69,76,76]):
  target=round(t*rate)
  while i<target:cap.grab();i+=1
  ok,b=cap.read();assert ok;i+=1
  x,y,w=np.load(f'../V0619/mesh{j}.npz')['q'][round(t*25-start+offset),:3]
  r=round(w*1.6);face=cv.resize(cv.getRectSubPix(b,(r,r),(float(x),float(y+10-w*.14))),(152,152))
  cv.putText(face,str(rate)+' '+str(t),(3,15),0,.4,(0,255,255));out.append(face)
 cap.release()
 return np.vstack([np.hstack(out[:6]),np.hstack(out[6:])])
cv.imwrite('comparison.jpg',np.vstack([crops(int(rate)) for rate in sys.argv[1:]]))
