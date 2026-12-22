from pathlib import Path
import cv2 as cv,struct,zipfile,hashlib
cv.setNumThreads(1)
apk=next(Path('.').glob('*.apk'))
with zipfile.ZipFile(apk) as z:
 for p in ['floor.png','studio.png']:
  assert z.read('assets/'+p)==Path('assets',p).read_bytes()
 for j in [*range(6),*range(7,19)]:
  with z.open('assets/matte%d.bin'%j) as f:
   import numpy as np
   sizes=[]
   for k in range(240):
    n=struct.unpack('>i',f.read(4))[0]
    m=cv.imdecode(np.frombuffer(f.read(n),np.uint8),0)
    assert m.shape==(630,360)
    sizes.append((m>128).sum())
   assert not f.read() and min(sizes)>8000 and np.max(np.abs(np.diff(sizes)))/np.mean(sizes)<.08
 print('18 x 240 packed mattes ok')
for item in ['chair','shoe','brush','earbuds','solar']:
 for typ in ['.png','.wav']:
  assert Path('check/assets/'+item+typ).read_bytes()==Path('../V0622/check/assets/'+item+typ).read_bytes()
print('inputs match')
