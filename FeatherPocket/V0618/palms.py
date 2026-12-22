import sys,cv2 as cv,numpy as np
from pathlib import Path
sys.path.insert(0,'../../.offline/reviewmp')
import mediapipe as mp
for k in ['A01','A02']:
 cap=cv.VideoCapture(str(next(Path('../../lab612/silent').glob(k+'*.mp4'))))
 with mp.solutions.hands.Hands(static_image_mode=True,max_num_hands=2,min_detection_confidence=.28) as hands:
  for i in range(0,240,8):
   ok,im=cap.read()
   for z in range(7):cap.grab()
   res=hands.process(im[:,:,::-1])
   palms=[]
   for hand in res.multi_hand_landmarks or []:
    q=np.array([(u.x*432,u.y*756) for u in hand.landmark])
    palms.append(q[[5,9,13,17]].mean(0).astype(int))
   if palms:print(k,round(i*25/24),sorted(palms,key=lambda p:p[0],reverse=k=='A02')[0])
