from replay import *
import sys,re
sys.path.insert(0,'../../.offline/reviewmp')
import mediapipe as mp
cv.setNumThreads(1)
names=['自然讲解','左右展示','近景推荐','卖点拆解','活力开场','下单引导']
seq=[[9,14,12,7,18,16],[7,8,17,3,15,10],[11,14,15,12,18,16],[12,17,2,18,8,15],[0,11,9,14,7,4],[14,13,8,12,16,5]]
starts=[0,0,0,0,0,0,0,14,12,0,10,12,34,20,12,112,76,21,69]
def audit(m,model):
 file=f'results/mix{m}.mp4'
 c=cv.VideoCapture(file);n=int(c.get(7));assert n==557 or n==556,n
 cuts=[0,87,169,255,299,391,472,n] if m in (0,1,4) else [0,87,168,255,299,390,472,n]
 rows=[];err=[]
 for j,lo,hi in zip(seq[m][:3]+[6]+seq[m][3:],cuts,cuts[1:]):
  if j==6:
   for i in range(lo,hi):c.grab()
   continue
  coords=meta(j);q=np.load(f'mesh{j}.npz')['q'];offset=min(starts[j],250-hi+lo)
  if j==7 and hi-lo<=156:offset=94
  tiles=[];scores=[];turn=[]
  for i in range(lo,hi):
   k=i-lo+offset;x,y,w=coords[k];ok,b=c.read();assert ok
   s=round(w*2.2);left=round(x-s/2);top=round(y-s*.63)
   crop=cv.getRectSubPix(b,(s,s),(left+(s-1)/2,top+(s-1)/2))
   res=model.process(cv.resize(crop,(320,320),interpolation=cv.INTER_AREA)[:,:,::-1])
   if res.multi_face_landmarks:
    p=np.array([(u.x*s+left,u.y*s+top-10) for u in res.multi_face_landmarks[0].landmark])
    diff=((p[61]+p[291])/2-p[2])-((q[k,4:6]+q[k,6:8])/2-q[k,8:])
   else:diff=np.array([np.nan]*2)
   scores.append(abs(diff[0])/w);turn.append(abs(q[k,3]));err.append([i,j,k,*diff,w])
   r=round(w*1.8);tile=cv.resize(cv.getRectSubPix(b,(r,r),(float(x),float(y-w*.2))),(165,165))
   cv.putText(tile,f'{m+1}.{j} {i/25:.2f}s',(2,15),0,.42,(0,255,255));tiles.append(tile)
  rows.append([tiles[0],tiles[len(tiles)//2],tiles[np.argmax(turn)],tiles[np.nanargmax(scores)]])
 np.savetxt(f'results/e{m}.csv',err,fmt='%.4f',delimiter=',')
 cv.imwrite(f'results/r{m}.jpg',np.vstack([np.hstack(r) for r in zip(*rows)]))
 e=np.array(err);print(m,n,'missing',np.isnan(e[:,3]).sum(),'horizontal absolute median p95 max px',np.nanpercentile(abs(e[:,3]),[50,95,100]),flush=True)
if __name__=='__main__':
 with mp.solutions.face_mesh.FaceMesh(static_image_mode=True,min_detection_confidence=.45) as model:
  for m in sys.argv[1:]:audit(int(m),model)
