import av, numpy as np, struct,cv2 as cv
from pathlib import Path
for f in [*Path('results').glob('mix*.mp4'),*Path('C:/Users/24968/Downloads').glob('*1797929359126.mp4')]:
 with av.open(str(f)) as c:
  s=c.streams.video[0];t=[];d=[];p=None
  for frame in c.decode(s):
   t.append(frame.time);im=frame.reformat(width=180,height=320,format='gray').to_ndarray()[:250]
   if p is not None:d.append(cv.absdiff(p,im).mean())
   p=im
  print(f.name,len(t),np.unique(np.round(np.diff(t)*1000,2))[:8],sum(np.array(d)==0),np.round(np.percentile(d,[10,50,95]),2),np.argsort(d)[-6:]+1,flush=True)
for j in [*range(6),*range(7,19)]:
 with open(f'assets/action{j}.bin','rb') as f:
  last=None;dup=[];dif=[]
  for i in range(250):
   n,*_=struct.unpack('>6i',f.read(24));data=f.read(n)
   if last==data:dup.append(i)
   last=data
   im=cv.imdecode(np.frombuffer(data,np.uint8),cv.IMREAD_REDUCED_GRAYSCALE_4)
   if i:dif.append(cv.absdiff(im,prev).mean())
   prev=im
  low=np.where(np.array(dif)<.12)[0]+1
  print(j,len(dup),dup[:12],len(low),low[:15],flush=True)
