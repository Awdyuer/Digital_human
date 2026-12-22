import cv2 as cv,numpy as np,subprocess as sp,struct
from pathlib import Path
def meta(j,old=False):
 out=[]
 with open(('../V0618/' if old else '')+f'assets/action{j}.bin','rb') as f:
  for k in range(250):
   size,x,y,w,mx,my=struct.unpack('>6i',f.read(24));f.seek(size,1);out.append((mx,my+10,w))
 return out
ff='../../.offline/bin/ffmpeg.exe'
if __name__=='__main__':
 exec(open('overview.py',encoding='utf8').read().split('a=[]')[0])
 raw=open('results/fixed.bin','rb')
 pipe=sp.Popen([ff,'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','720x1280','-r','25','-i','-','-i',str(file),'-map','0:v','-map','1:a','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-c:a','copy','fixed.mp4'],stdin=sp.PIPE)
 old,new=[{j:meta(j,o) for j in (9,14,16)} for o in (True,False)]
 yy,xx=np.ogrid[100:660,135:585];a=[]
 for i in range(n):
  ok,im=c.read();assert ok
  if not 172<=i<214:
   j,k=(9,i) if i<84 else ((14,i-72) if i<172 else (16,i-138))
   idx,l=struct.unpack('>ii',raw.read(8));assert idx==i
   face=cv.imdecode(np.frombuffer(raw.read(l),np.uint8),1)
   tile=im[100:660,135:585];before=im.copy()
   alpha=0
   for x,y,w in (old[j][k],new[j][k]):
    alpha=np.maximum(alpha,np.clip((1-((xx-x)/(.445*w))**2-((yy-y)/(.28*w))**2)*3,0,1))
   alpha=alpha[...,None];tile[:]=np.rint(face*alpha+tile*(1-alpha))
   if i in [0,2,4,48,105,248]:
    def crop(b):
     r=int(w*1.85);return cv.resize(cv.getRectSubPix(b,(r,r),(float(x),float(y-w*.14))),(202,202))
    b=np.vstack([crop(before),crop(im)]);cv.putText(b,f'{i/25:.2f}s',(6,18),0,.52,(0,255,255));a.append(b)
  pipe.stdin.write(im.tobytes())
 pipe.stdin.close();assert pipe.wait()==0;cv.imwrite('before_after.jpg',np.hstack(a))
