"""Compare matching product regions. Each column is the same timestamp across releases."""
from pathlib import Path
import av,cv2 as cv,numpy as np,sys
def compare(name):
 times={'chair':[.5,4,6],'shoe':[1,4.5,7],'brush':[.65,1.5,2,2.8],'solar':[.3,1.1,2,2.9],'earbuds':[1,4.9,6.3]}[name]
 rows=[]
 for folder in ['../V0622/results','results']:
  tiles=[]
  with av.open(f'{folder}/{name}.mp4') as c:
   c.streams.video[0].thread_type='AUTO'
   for i,f in enumerate(c.decode(video=0)):
    if i not in [round(t*50) for t in times]:continue
    x=100 if name=='chair' and not tiles else 200
    y=555 if name=='solar' else 700
    if name=='chair':y=770
    if name=='brush':y=644
    if name=='earbuds':y=617
    tile=f.to_ndarray(format='bgr24')[y:y+340,x-100:x+420]
    tiles.append(cv.resize(tile,(312,204),interpolation=cv.INTER_AREA))
    if len(tiles)==len(times):break
  assert len(tiles)==len(times)
  rows.append(np.hstack(tiles))
 cv.imwrite('results/'+name+'-compare.jpg',np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,94])
for name in sys.argv[1:]:compare(name)
