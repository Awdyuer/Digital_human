import av,cv2 as cv,numpy as np,sys,hashlib,json,re
from pathlib import Path
cv.setNumThreads(1)
def analyze(rate):
 path=Path(f'results/shoe{rate}.mp4')
 with av.open(str(path)) as c:
  s=c.streams.video[0];s.thread_type='AUTO'
  t=[];dup=0;prev=None;frames=[];thumb=[];diff=[]
  for f in c.decode(s):
   t.append(f.time)
   p=f.planes[0]
   y=np.frombuffer(p,dtype='u1',count=p.line_size*p.height).reshape(p.height,-1)[:,:720]
   if prev is not None:
    dup+=int(np.array_equal(y,prev))
    diff.append(cv.absdiff(y[110:940:3,120:600:3],prev[110:940:3,120:600:3]).mean())
   prev=y.copy()
   if len(t)==1 or (len(t)-1)%rate==0:thumb.append(cv.resize(f.to_ndarray(format='bgr24'),(126,224),interpolation=cv.INTER_AREA))
  assert s.width==720 and s.height==1280 and np.max(abs(np.diff(t)-1/rate))<.0001
  print(rate,'frames',len(t),'duration',len(t)/rate,'exact luma repeats',dup,'dt ms',np.round(np.percentile(np.diff(t),[0,100])*1000,4),'cuts',np.round((np.argsort(diff)[-6:]+1)/rate,3),'MB',path.stat().st_size/1e6)
  while len(thumb)%8:thumb.append(thumb[-1])
  cv.imwrite(f'results/thumb{rate}.jpg',np.vstack([np.hstack(thumb[i:i+8]) for i in range(0,len(thumb),8)]))
 with av.open(str(path)) as c:
  audio=hashlib.sha256(b''.join(bytes(p) for p in c.demux(audio=0))).hexdigest();print(audio)
 return audio
if __name__=='__main__':assert len(set(analyze(int(x)) for x in sys.argv[1:]))==1
