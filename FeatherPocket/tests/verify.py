import cv2,numpy as np,subprocess,zipfile
frames=[]
for i in range(1,7):
 path=f'ToothbrushSamples/0{i}.mp4'
 cap=cv2.VideoCapture(path)
 n=0
 while True:
  ok,img=cap.read()
  if not ok: break
  if n==(88 if i==6 else 54):frames.append(cv2.resize(img,(225,400),interpolation=cv2.INTER_AREA))
  n+=1
 x=np.frombuffer(subprocess.check_output(['../.offline/bin/ffmpeg.exe','-v','error','-i',path,'-f','f32le','-']),dtype='float32')
 print(i,n,cap.get(5),len(x)/16000)
 assert cap.get(5)==25 and abs(n/25-len(x)/16000)<.041 and np.max(np.abs(x))>.01
cv2.imwrite('ToothbrushSamples/overview.jpg',np.vstack([np.hstack(frames[:3]),np.hstack(frames[3:])]))
with zipfile.ZipFile('FeatherPocket.apk') as z:print('apk error:',z.testzip())
