from pathlib import Path
import av,numpy as np,hashlib,zipfile
import cv2 as cv
for tag in ('old','new'):
 log=Path(tag+'.log').read_text(encoding='utf-8-sig')
 assert 'INSTRUMENTATION_CODE: -1' in log and 'error=' not in log
 for key in ['brush','shoe','earbuds','chair','solar']:
  assert 'RESULT: '+key+'=' in log
  img=cv.imread('results/'+tag+'/'+key+'.png',-1)
  assert img.shape[2]==4
  mask=img[:,:,3]
  assert mask.min()==0 and mask.max()==255
  if tag=='new':
   h,w=mask.shape
   stats=cv.connectedComponentsWithStats((mask<128).astype('uint8'))[2][1:]
   holes=[int(k) for x,y,ww,hh,k in stats if min(x,y)>0 and x+ww<w and y+hh<h]
   if key=='shoe':assert max(holes,default=0)<500,holes
   if key=='chair':assert sum(k>1000 for k in holes)>=5
   if key=='brush':assert h>1150
   if key=='solar':assert w>310
def audio_hash(f):
 with av.open(str(f)) as c:return hashlib.sha256(b''.join(bytes(p) for p in c.demux(audio=0))).hexdigest()
path='results/new/earbuds.mp4'
with av.open(path) as c:
 v=c.streams.video[0];v.thread_type='AUTO'
 t=[f.time for f in c.decode(video=0)]
 assert len(t)==766 and v.width==720 and v.height==1280 and np.max(abs(np.diff(t)-.02))<.0001
 print(len(t),v.width,v.height,v.average_rate)
assert audio_hash(path)==audio_hash('../V0623/results/earbuds.mp4')
with zipfile.ZipFile(next(Path('.').glob('*.apk'))) as z:assert z.testzip() is None
print('five pairs, audio, video and APK CRC verified')
