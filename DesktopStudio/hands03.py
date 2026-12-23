import sys,cv2 as cv,numpy as np,struct
from pathlib import Path
sys.path.insert(0,'../.offline/reviewmp')
import mediapipe as mp
data=np.zeros((19,240,2,21,2),'f')
for a in [*range(6),*range(7,19)]:
 with open(f'../FeatherPocket/V0626/assets/action{a}.bin','rb') as f,mp.solutions.hands.Hands(max_num_hands=2,min_detection_confidence=.4,min_tracking_confidence=.5) as hands:
    for k in range(240):
        n=struct.unpack('>6i',f.read(24))[0];raw=f.read(n)
        if k%2:continue
        b=cv.imdecode(np.frombuffer(raw,np.uint8),cv.IMREAD_REDUCED_COLOR_2)
        for hand in hands.process(cv.cvtColor(b,cv.COLOR_BGR2RGB)).multi_hand_landmarks or []:
            pts=np.array([(v.x*720,v.y*1260) for v in hand.landmark])
            if pts[9,1]<260:continue
            side=int(pts[9,0]>360)
            data[a,k,side]=pts
    print(a,(data[a,:,:,0,0]>0).sum(),flush=True)
    for side in range(2):
        d=data[a,:,side];good=np.flatnonzero(d[:,0,0]>0)
        for i,j in zip(good,good[1:]):
            if j-i<=10 and np.linalg.norm(d[i,9]-d[j,9])<140:
                d[i:j]=np.linspace(d[i],d[j],j-i,endpoint=False)
        if len(good) and good[-1]==238:d[239]=d[238]
np.save('hands03.npy',np.rint(data).astype('int16'))
