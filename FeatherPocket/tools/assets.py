import sys, cv2, struct, shutil
from pathlib import Path
r=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(r/'FeatherTalk'))
import face_utils as fu
a=r/'FeatherPocket/assets'
d=r/'.offline/feather-host'
with open(a/'host.bin','wb') as f:
 for i in range(750):
  jpg=(d/f'full_body_img/{i}.jpg').read_bytes()
  lm=fu.read_landmarks(str(d/f'landmarks/{i}.lms'))
  x,y,x2,y2=fu.compute_face_bbox(lm)
  assert x>=0 and y>=0 and x2<432 and y2<756
  mx,my=(lm[90:110].min(0)+lm[90:110].max(0))/2
  f.write(struct.pack('>6i',len(jpg),x,y,x2-x,round(mx),round(my)))
  f.write(jpg)
  if i==20:
   shutil.copyfile(d/f'full_body_img/{i}.jpg',a/'cover.jpg')
   print(x,y,x2,y2,mx,my)
shutil.copyfile(r/'.offline/host-validation/heldout.wav',a/'demo.wav')
shutil.copyfile(r/'FeatherTalk/LICENSE',a/'FeatherTalk-LICENSE.txt')
