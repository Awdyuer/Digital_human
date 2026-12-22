import cv2 as cv,numpy as np,struct,hashlib
from pathlib import Path
for j in [*range(6),*range(7,19)]:
 p=Path(f'assets/action{j}.bin');q=Path(f'assets/warp{j}.bin')
 assert q.stat().st_size==239*46*80*4
 with p.open('rb') as f:
  prev=None
  for k in range(240):
   n,x,y,w,mx,my=struct.unpack('>6i',f.read(24))
   a=f.read(n);assert a!=prev and len(a)==n and n<=524288;prev=a
  assert not f.read()
 print(j,k+1)
for x,y in [('check/assets/speed12.wav','../V0619/results/speed12.wav'),('check/assets/shoe.png','../V0619/check/assets/shoe.png')]:
 assert Path(x).read_bytes()==Path(y).read_bytes()
print('same inputs')
