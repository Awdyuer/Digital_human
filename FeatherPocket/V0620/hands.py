import cv2 as cv, numpy as np,sys
cv.setNumThreads(1)
for fps in [int(x) for x in sys.argv[1:]]:
 c=cv.VideoCapture(f'results/shoe{fps}.mp4');m=[];a=[];p=None
 for i in range(2*fps+1):
  ok,frame=c.read();assert ok
  g=cv.cvtColor(frame[350:850,20:320],cv.COLOR_BGR2GRAY)
  if p is not None:
   flow=cv.calcOpticalFlowFarneback(p,g,None,.5,4,23,4,7,1.5,0)
   d=np.linalg.norm(flow,axis=2)
   m.append(np.percentile(d,98))
  p=g
  if i in [round(t*fps) for t in (.44,.56,.68,.80,.92,1.04)]:
   a.append(cv.resize(frame[330:830,40:340],(144,240)))
 c.release()
 m=np.array(m);print(fps,'peak time',np.argmax(m)/fps,'median/p90/peak',np.percentile(m,[50,90,100]).round(2),'sum',round(sum(m)))
 cv.imwrite(f'results/hand{fps}.jpg',np.hstack(a))
