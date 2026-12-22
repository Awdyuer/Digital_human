from pathlib import Path
import numpy as np,cv2 as cv,struct,concurrent.futures
cv.setNumThreads(1)
src=Path('../V0619/assets');dst=Path('assets')
yy,xx=np.mgrid[0:80,0:46].astype('f');xx*=359/45;yy*=629/79
def process(j):
 alg=cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_FAST)
 alg.setFinestScale(1)
 def motion(a,b):
  field=alg.calc(a,b,None)
  v=cv.remap(field,xx,yy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
  v[[0,-1],:,:]=0;v[:,[0,-1],:]=0
  return np.rint(np.clip(v*8,-127,127)).astype('i1').tobytes()
 last=None;k=0
 with (src/f'action{j}.bin').open('rb') as f,(dst/f'action{j}.bin').open('wb') as out,(dst/f'warp{j}.bin').open('wb') as warp:
  for i in range(250):
   header=f.read(24);size=struct.unpack('>i',header[:4])[0];data=f.read(size)
   assert (data==last)==(i%25==13)
   if data==last:continue
   im=cv.imdecode(np.frombuffer(data,np.uint8),cv.IMREAD_REDUCED_GRAYSCALE_2)
   if k:warp.write(motion(prev,im)+motion(im,prev))
   out.write(header+data);prev=im;last=data;k+=1
  assert k==240
 print(j,k,flush=True)
with concurrent.futures.ThreadPoolExecutor(5) as pool:list(pool.map(process,[*range(6),*range(7,19)]))
