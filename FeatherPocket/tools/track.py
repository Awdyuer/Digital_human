import numpy as np,cv2,struct
from scipy.ndimage import gaussian_filter1d
for a in [1,3]:
 pts=[]
 with open(f'assets/action{a}.bin','rb') as f:
  for i in range(250):
   n,*_=struct.unpack('>6i',f.read(24))
   im=cv2.imdecode(np.frombuffer(f.read(n),np.uint8),1)
   palms=[]
   for l,r in ([(0,133)] if a==1 else [(110,216),(216,320)]):
    b,g,red=cv2.split(im[196:412,l:r].astype('int16'))
    y,x=np.where((red-g>20)&(red>145)&(red-b>24))
    if len(x)<80:break
    palms.append((np.median(x)+l,np.percentile(y,12)+196))
   pts.append(np.mean(palms,axis=0) if len(palms)==(1 if a==1 else 2) else [np.nan]*2)
 pts=np.array(pts)
 t=np.where(np.isfinite(pts[:,0]))[0]
 for j in range(2):pts[:,j]=gaussian_filter1d(np.interp(np.arange(250),t,pts[t,j]),1.15)
 print(a,t.min(),t.max(),pts[::10].round().astype(int).tolist())
 open(f'assets/track{a}.bin','wb').write(pts.round().astype('>i2').tobytes())
