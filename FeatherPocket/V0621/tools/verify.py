import numpy as np, cv2,subprocess,sys,soundfile as sf
from pathlib import Path
from scipy.signal import correlate
base=Path(__file__).resolve().parents[1]
p=Path(sys.argv[1])
cap=cv2.VideoCapture(str(p))
imgs=[]
while True:
 ok,f=cap.read()
 if not ok:break
 if len(imgs)%25==12:imgs.append(f[292:420,136:296])
 else:imgs.append(None)
print(len(imgs),cap.get(5),cap.get(3),cap.get(4))
assert len(imgs)==300 and cap.get(5)==25
faces=[x for x in imgs if x is not None]
cv2.imwrite(str(base/'Mouth.jpg'),np.vstack([np.hstack(faces[i:i+4]) for i in (0,4,8)]))
x=np.frombuffer(subprocess.check_output([str(base.parent/'.offline/bin/ffmpeg.exe'),'-v','error','-i',str(p),'-f','f32le','-ac','1','-ar','16000','-']),dtype='<f4')
y=sf.read(base/'assets/demo.wav')[0]
z=correlate(x,y)
print('decoded samples',len(x),'input',len(y),'offset samples',np.argmax(z)-len(y)+1,'correlation',z.max()/np.linalg.norm(x)/np.linalg.norm(y))
assert abs(np.argmax(z)-len(y)+1)<160 and z.max()/np.linalg.norm(x)/np.linalg.norm(y)>.95
