from pathlib import Path
import os,sys,cv2,struct,numpy as np,torch
root=Path(__file__).resolve().parents[1]
os.chdir(root.parent/'FeatherTalk/data_utils')
sys.path.insert(0,os.getcwd())
from get_landmark import Landmark
torch.set_num_threads(3)
cv2.setNumThreads(3)
det=Landmark()
@torch.no_grad()
def pack(i):
 c=cv2.VideoCapture(str(root/f'motions/{i}.mp4'))
 widths=[]
 with open(root/f'assets/action{i}.bin','wb') as out:
  last=-1
  for k in range(250):
   n=round(k*24/25)
   if n!=last:
    ok,img=c.read()
    assert ok
    last=n
    tmp=str(root/'build/face.png')
    cv2.imwrite(tmp,img[:400])
    lm,x,y=det.detect(tmp)
    lm=(lm+[x,y])*432/768
    x,y,w=round(lm[1,0]),round(lm[52,1]),round(lm[31,0]-lm[1,0])
    mx,my=np.rint((lm[90:110].min(0)+lm[90:110].max(0))/2).astype(int)
    assert 25<w<110 and x<mx<x+w and y<my<y+w and my<200,(i,k,x,y,w,mx,my)
    widths.append(w)
    jpg=cv2.imencode('.jpg',cv2.resize(img,(432,756),interpolation=cv2.INTER_AREA),[1,91])[1].tobytes()
   out.write(struct.pack('>6i',len(jpg),x,y,w,mx,my)+jpg)
 print(i,min(widths),max(widths),flush=True)
for i in range(6):pack(i)
