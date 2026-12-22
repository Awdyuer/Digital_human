import cv2, subprocess,numpy as np,zipfile
from pathlib import Path
file='Toothbrush-v04.mp4'
c=cv2.VideoCapture(file)
frames=[]
while True:
 ok,f=c.read()
 if not ok:break
 frames.append(f)
n=len(frames)
x=np.frombuffer(subprocess.check_output(['../.offline/bin/ffmpeg.exe','-v','error','-i',file,'-f','f32le','-']),dtype='float32')
print(n,c.get(5),len(x)/16000,np.max(np.abs(x)))
assert c.get(5)==25 and abs(len(x)/16000-n/25)<.041 and np.max(np.abs(x))>.01
weights=[18,33,17,23,17] if n<480 else [18,33,19,17,23,17,20]
bounds=(np.cumsum([0]+weights)*n//sum(weights))
print('cuts',bounds)
images=[cv2.resize(frames[(l+r)//2],(216,384),interpolation=cv2.INTER_AREA) for l,r in zip(bounds,bounds[1:])]
cv2.imwrite('Toothbrush-v04-preview.jpg',np.hstack(images))
track=np.fromfile('assets/track1.bin',dtype='>i2').reshape(-1,2)
ys=[];observed=[]
for i in range(28,bounds[2]-bounds[1]):
 p=frames[i+bounds[1]][80:300,:157].astype(int)
 y,x=np.where((p[:,:,1]-p[:,:,2]>29)&(p[:,:,1]>100))
 if len(y)>20:observed.append(np.median(y)+80);ys.append(track[i,1])
print('tracked frames',len(ys),'correlation',np.corrcoef(observed,ys)[0,1])
with zipfile.ZipFile('FeatherPocket.apk') as apk:assert apk.testzip() is None
