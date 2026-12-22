import av,cv2 as cv,numpy as np,sys,json,hashlib
from pathlib import Path
cv.setNumThreads(1)
def check(name):
 path=Path('results')/(name+'.mp4')
 with av.open(str(path)) as c:
  v=c.streams.video[0];v.thread_type="AUTO"
  assert v.width==720 and v.height==1280
  t=[];tiles=[];n=v.frames;indices=np.rint(np.linspace(9,n-12,12)).astype(int)
  for im in c.decode(v):
   if len(t) in indices:
    a=cv.resize(im.to_ndarray(format='bgr24'),(172,306),interpolation=cv.INTER_AREA)
    cv.putText(a,f'{im.time:.1f}',(6,300),0,.42,(20,20,20));tiles.append(a)
   t.append(im.time)
  assert n==len(t) and np.max(abs(np.diff(t)-.02))<.0001
 with av.open(str(path)) as c:
  audio=c.streams.audio[0];samples=sum(f.samples for f in c.decode(audio));sec=samples/audio.rate
 assert abs(sec-n/50)<.08
 cv.imwrite(f'results/{name}.jpg',np.vstack([np.hstack(tiles[i:i+6]) for i in (0,6)]))
 print(name,n,round(n/50,2),round(sec,3),round(path.stat().st_size/1e6,2),flush=True)
 if name=='shoe' and Path('../V0620/results/shoe50.mp4').is_file():
  def audio_hash(f):
   with av.open(str(f)) as c:return hashlib.sha256(b''.join(bytes(p) for p in c.demux(audio=0))).hexdigest()
  print('same audio',audio_hash(path)==audio_hash('../V0620/results/shoe50.mp4'))
for name in sys.argv[1:]:check(name)
