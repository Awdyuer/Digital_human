from pathlib import Path
import cv2,subprocess,numpy as np,zipfile
path="AirPods-v06.mp4"
c=cv2.VideoCapture(path)
n=int(c.get(7))
print("format",n,c.get(5),c.get(3),c.get(4))
assert c.get(5)==25 and c.get(3)==720 and c.get(4)==1280
audio=np.frombuffer(subprocess.check_output(['../.offline/bin/ffmpeg.exe','-v','error','-i',path,'-f','f32le','-']),dtype='float32')
print('audio seconds',len(audio)/16000,'peak',np.max(np.abs(audio)))
assert abs(len(audio)/16000-n/25)<.041 and np.max(np.abs(audio))>.01
weights=[16,30,24,23,15] if n<480 else [16,30,19,24,23,15,20]
cuts=np.cumsum([0]+weights)*n//sum(weights)
print('cuts',cuts)
indices=[int(l+(r-l)*(.84 if i==len(weights)-3 else .58)) for i,(l,r) in enumerate(zip(cuts,cuts[1:]))]
frames=[];subs=[]
for i in range(n):
 ok,b=c.read()
 assert ok
 if i in indices:
  frames.append(cv2.resize(b,(240,427),interpolation=cv2.INTER_AREA))
  cv2.imwrite(f'build/shot{len(frames)}.jpg',b)
 if i%15==0:subs.append(cv2.resize(b[990:1100],(310,48)))
cv2.imwrite('AirPods-v06-preview.jpg',np.hstack(frames))
cv2.imwrite('build/subs.jpg',np.vstack(subs))
with zipfile.ZipFile('FeatherPocket.apk') as apk:
 assert apk.testzip() is None
 print("APK CRC passed")
