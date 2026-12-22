import sys,cv2 as cv,numpy as np,struct
sys.path.insert(0,'../../.offline/reviewmp')
import mediapipe as mp
from pathlib import Path
cv.setNumThreads(1)
for j in [0,1,2,3,4,5,7,8,9,10,11,12,13,14,15,16,17,18]:
 path=Path(f'../V0618/assets/action{j}.bin')
 q=[];old=[]
 with mp.solutions.face_mesh.FaceMesh(static_image_mode=True,min_detection_confidence=.45) as model,path.open('rb') as f:
  for i in range(250):
   n,x,y,w,mx,my=struct.unpack('>6i',f.read(24));im=cv.imdecode(np.frombuffer(f.read(n),np.uint8),1)
   old.append([mx,my,w,((mx-x)/w-.5)/.46])
   s=round(w*2.2);left=round(mx-s/2);top=round(my-s*.63)
   crop=cv.getRectSubPix(im,(s,s),(left+(s-1)/2,top+(s-1)/2))
   res=model.process(cv.resize(crop,(320,320),interpolation=cv.INTER_AREA)[:,:,::-1])
   if not res.multi_face_landmarks:q.append([np.nan]*10);continue
   p=np.array([(u.x*s+left,u.y*s+top) for u in res.multi_face_landmarks[0].landmark]);eye=np.linalg.norm(p[33]-p[263])
   q.append([*(p[13]+p[14])/2,eye*1.54,(p[1,0]-(p[33]+p[263])[0]/2)/eye,*p[61],*p[291],*p[2]])
 q=np.array(q);old=np.array(old)
 diff=np.linalg.norm(q[:,:2]-old[:,:2],axis=1)
 print(j,'missing',np.isnan(q[:,0]).sum(),'median, max',np.round(np.nanpercentile(diff,[50,100]),1),'bad',np.where(diff>8)[0][:15], 'first',q[0].round(1),flush=True)
 np.savez(f'mesh{j}.npz',q=q,old=old)


