from pathlib import Path
import cv2 as cv,numpy as np,struct
r=Path.cwd().parents[1];d=Path('assets')
for j in range(1,13):
 k=f'A{j:02}';retry=j in (3,4)
 f=r/f'lab612/retry/{k}.mp4' if retry else next((r/'lab612/silent').glob(k+'*.mp4'))
 q=np.load((Path('.') if retry else r/'逐条质检')/(k+'m.npy'))
 assert np.isfinite(q).all()
 q=cv.GaussianBlur(q,(1,5),0,.85)
 cap=cv.VideoCapture(str(f));last=-1;neutral=int(np.argmin(q[:240,3]+abs(q[:240,4])*.11))
 print(k,neutral,round(q[neutral,3],3),flush=True)
 with (d/f'action{j+6}.bin').open('wb') as out:
  for i in range(250):
   u=round(i*24/25)
   if u!=last:
    ok,x=cap.read();assert ok;last=u
    x=cv.resize(x,(720,1260),interpolation=cv.INTER_AREA)
    jpg=cv.imencode('.jpg',x,[1,87])[1].tobytes()
    mx,my,w=np.rint(q[u,:3]*[.9375,.9375,1.54*.9375]).astype(int)
    left=round(mx-w*(.5+np.clip(q[u,4]*.46,-.18,.18)))
    assert 0<mx-w*.5<720-w and 0<my-w*.35<1260-w and len(jpg)<524288
    payload=struct.pack('>6i',len(jpg),left,round(my-w*.35),w,mx,my)+jpg
    if u==neutral:(d/f'rest{j+6}.bin').write_bytes(payload)
   out.write(payload)
 cap.release()
for j in [*range(6),*range(7,19)]:
 with (d/f'action{j}.bin').open('rb') as f:
  for i in range(250):
   n=struct.unpack('>6i',f.read(24))[0];jpg=f.read(n);assert len(jpg)==n
   if i==[24,50,57,57,68,60,0,62,65,70,47,60,88,83,68,172,119,95,132][j]:
    cv.imwrite(str(d/f'pose{j}.jpg'),cv.resize(cv.imdecode(np.frombuffer(jpg,np.uint8),1),(144,252),interpolation=cv.INTER_AREA))
