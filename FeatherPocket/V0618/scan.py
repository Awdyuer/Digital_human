from pathlib import Path
import cv2 as cv, numpy as np, sys
r=Path.cwd().parents[1]
sys.path.insert(0,str(r/'.offline/reviewmp'))
import mediapipe as mp
rows=[]
for j in range(1,13):
 k=f'A{j:02}'
 retry=j in [3,4]
 f=r/f'lab612/retry/{k}.mp4' if retry else next((r/'lab612/silent').glob(k+'*.mp4'))
 c=cv.VideoCapture(str(f));print(k,c.get(3),c.get(4),c.get(5),flush=True)
 if retry:
  data=[]
  with mp.solutions.face_mesh.FaceMesh(min_detection_confidence=.32) as m:
   for i in range(241):
    ok,x=c.read();assert ok
    res=m.process(cv.resize(x,(384,672))[:,:,::-1])
    if not res.multi_face_landmarks:data.append([np.nan]*6);continue
    q=np.array([(u.x*768,u.y*1344) for u in res.multi_face_landmarks[0].landmark])
    w=np.linalg.norm(q[33]-q[263])
    data.append([*(q[13]+q[14])/2,w,np.linalg.norm(q[13]-q[14])/w,(q[1,0]-(q[33]+q[263])[0]/2)/w,0])
  np.save(k+'m',data);print(k,'missing',np.isnan(data).sum()/6)
 row=[]
 for t in [3,46,86,132,175,222]:
  c.set(1,t);ok,x=c.read();row.append(cv.resize(x,(102,178)))
 c.release();rows.append(np.hstack(row))
cv.imwrite('clips.jpg',np.hstack([np.vstack(rows[:6]),np.vstack(rows[6:])]))
