"""Regression test for detached wrist below the desk on the two forward gestures."""
import av,cv2 as cv,numpy as np,sys
from pathlib import Path
def check(name):
 with av.open('results/'+name+'.mp4') as f:
  f.streams.video[0].thread_type='AUTO'
  area=[]
  for i,frame in enumerate(f.decode(video=0)):
   if i>150:break
   # Exclude four rows of moving desk seam and its codec block at the horizon. 
   img=frame.to_ndarray(format='bgr24')[810:942,350:640]
   if not i:ref=img.copy()
   delta=np.max(cv.absdiff(img,ref),axis=2)
   area.append(int(np.count_nonzero(delta>28)))
  idle=max(area[:49])
  active=max(area[85:116])
  print(name,'changed pixels below desk, rest vs reach',idle,active)
  assert idle<500 and active>2000, (name,idle,active)
for name in sys.argv[1:]:check(name)

