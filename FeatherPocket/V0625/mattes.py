from base import *
import concurrent.futures
cv.setNumThreads(1)
def mask(j,b):
 h,w=b.shape[:2]
 # Robust neutral wall samples from both upper corners of each take.
 pix=np.vstack([b[:215,:21].reshape(-1,3),b[:215,-21:].reshape(-1,3)]).astype('f')
 bg=np.median(pix,axis=0)
 blue,green,red=cv.split(b.astype('f'))
 dr=red-green-bg[2]+bg[1];db=blue-green-bg[0]+bg[1]
 d=np.maximum.reduce([abs(dr)*2.5,abs(db)*3.,abs(dr-db)*1.8, bg[1]-green])
 a=(d>24).astype('uint8')
 if j in (2,3,4):a[311:,273:]=0
 if j<11:
  a[463:]=(green[463:]<100)
  a[463:,:43]=0; a[463:,317:]=0
 else:
  a[500:]=0
 a=cv.morphologyEx(a,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
 n,l,stats,cent=cv.connectedComponentsWithStats(a)
 a=(l==stats[1:,4].argmax()+1).astype('uint8')
 contours,_=cv.findContours(a,cv.RETR_CCOMP,cv.CHAIN_APPROX_SIMPLE)
 for co in contours:
  if cv.contourArea(co)<470:cv.drawContours(a,[co],0,1,-1)
 return cv.GaussianBlur(a*255,(5,5),.93)
def process(j):
 with open(f'assets/matte{j}.bin','wb') as out:
  for k,(jpeg,geo) in enumerate(frames(j)):
   b=cv.imdecode(np.frombuffer(jpeg,np.uint8),cv.IMREAD_REDUCED_COLOR_2)
   a=mask(j,b)
   data=cv.imencode('.jpg',a,[cv.IMWRITE_JPEG_QUALITY,94])[1]
   out.write(struct.pack('>i',len(data)));out.write(data)
 print(j,flush=True)
if __name__=='__main__':
 import sys
 if 'run' in sys.argv:
  with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(process,ids))
 else:
  imgs=[]
  for j in ids:
   jpeg,geo=list(frames(j))[56]
   b=cv.imdecode(np.frombuffer(jpeg,np.uint8),cv.IMREAD_REDUCED_COLOR_2)
   a=mask(j,b)
   imgs.append(cv.resize(a[:530],(144,212)))
  cv.imwrite('mattes.jpg',np.vstack([np.hstack(imgs[i:i+6]) for i in (0,6,12)]))
