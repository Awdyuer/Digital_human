import cv2 as cv,numpy as np,struct
def frames(j):
 with open(f'assets/action{j}.bin','rb') as f:
  for k in range(240):
   n,*geo=struct.unpack('>6i',f.read(24))
   yield f.read(n),geo
ids=[*range(6),*range(7,19)]
if __name__=='__main__':
 imgs=[]
 for j in ids:
  a,d=list(frames(j))[56];b=cv.imdecode(np.frombuffer(a,np.uint8),1);b=cv.resize(b,(154,269))
  cv.putText(b,str(j),(3,20),0,.6,(255,255,255));imgs.append(b)
 cv.imwrite('bases.jpg',np.vstack([np.hstack(imgs[i:i+6]) for i in (0,6,12)]))
 print(cv.imread('assets/studio.png').shape)

