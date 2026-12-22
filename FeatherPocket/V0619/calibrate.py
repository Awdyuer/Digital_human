from pathlib import Path
import numpy as np,cv2 as cv,struct
def smooth(q,sigma=.65):
 return cv.GaussianBlur(q,(1,5),sigmaX=0,sigmaY=sigma,borderType=cv.BORDER_REPLICATE)
ids=[*range(6),*range(7,19)]
for j in ids:
 data=np.load(f'mesh{j}.npz');q=data['q'];old=data['old']
 valid=np.isfinite(q).all(1)&(q[:,2]>old[:,2]*.58)&(q[:,2]<old[:,2]*1.45)
 assert valid.sum()>235,(j,valid.sum())
 for col in q.T:col[:]=np.interp(np.arange(len(col)),np.where(valid)[0],col[valid])
 # Never use a whole-frame cold start as the mouth anchor. Smooth only along time within this action.
 a=smooth(q);width=smooth(q[:,2:3],1.2).ravel()
 if j in (1,4,10):width=np.maximum(width,.91*np.median(width))
 ang=smooth(np.arctan2(q[:,7]-q[:,5],q[:,6]-q[:,4])[:,None],1.).ravel()
 assert np.isfinite(a).all() and np.max(np.abs(np.diff(a[:,:2],axis=0)))<25
 src=Path('../V0618/assets');out=Path('assets')
 neutral=[0,0,143,215,248,197][j] if j<6 else None
 if j>=7:rest=(src/f'rest{j}.bin').read_bytes()[24:]
 with (src/f'action{j}.bin').open('rb') as f,(out/f'action{j}.bin').open('wb') as dest:
  geom=[]
  for i in range(250):
   size=struct.unpack('>6i',f.read(24))[0];jpg=f.read(size)
   mx,my=map(round,a[i,:2]);w=round(width[i]);x=round(mx-w*(.5+np.clip(a[i,3]*.46,-.18,.18)));y=round(my-w*.35)
   assert w>50 and 0<=mx-w*.5<=720-w and 0<=y<=1260-w
   payload=struct.pack('>6i',size,x,y,w,mx,my)+jpg;dest.write(payload)
   if j>=7 and jpg==rest:neutral=i;(out/f'rest{j}.bin').write_bytes(payload)
   geom.append([ang[i],(mx-a[i,4])/w,(a[i,6]-mx)/w,(my-a[i,9])/w])
 assert neutral is not None,j
 (out/f'face{j}.dat').write_bytes(struct.pack('>f',ang[neutral])+np.array(geom,dtype='>f4').tobytes())
 err=np.linalg.norm(old[:,:2]-q[:,:2],axis=1);now=np.linalg.norm(np.rint(a[:,:2])-q[:,:2],axis=1)
 print(j,neutral,round(err.max(),2),round(now.max(),2),round(abs(ang).max(),2),flush=True)
