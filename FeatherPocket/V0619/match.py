exec(open("overview.py",encoding="utf8").read().split("a=[]")[0])
import struct
c.set(1,0)
from itertools import groupby
def frames(id):
 with open(f'../V0618/assets/action{id}.bin','rb') as f:
  for i in range(250):
   size,x,y,w,mx,my=struct.unpack('>6i',f.read(24))
   im=cv.imdecode(np.frombuffer(f.read(size),np.uint8),1)
   yield im,(x,y,w,mx,my)
def feat(im):return cv.resize(im[30:760,180:540],(36,73),interpolation=cv.INTER_AREA).astype('f')
def roi(im,mx,my,w):
 return cv.resize(cv.getRectSubPix(im,(int(w*1.95),int(w*1.55)),(float(mx),float(my-w*.27))),(168,134))
if __name__=='__main__':
 fs=[];meta=[]
 for id in [9,14,16]:
  for j,(im,box) in enumerate(frames(id)):
   fs.append(feat(im)[::2,::2]);meta.append((id,j,*box))
 fs=np.array(fs);seq=[];tiles=[]
 for i in range(n):
  ok,im=c.read();im=im[10:-10];dist=abs(fs-feat(im)[::2,::2]).mean((1,2,3));k=dist.argmin();id,j,x,y,w,mx,my=meta[k]
  seq.append((id,j,x,y,w,mx,my,round(dist[k],1)))
  if i<10 or (i%8==0 and dist[k]<20):
   b=roi(im,mx,my,w);cv.putText(b,f'{i} {id}/{j}',(2,15),0,.45,(0,255,255));tiles.append(b)
 np.savetxt('match.csv',seq,fmt='%.1f');print([(k,len(list(g))) for k,g in groupby(seq,key=lambda x:x[0] if x[-1]<20 else -1)])
 while len(tiles)%6:tiles.append(tiles[-1])
 cv.imwrite('mouths.jpg',np.vstack([np.hstack(tiles[j:j+6]) for j in range(0,len(tiles),6)]))
