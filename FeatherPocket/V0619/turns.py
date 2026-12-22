from replay import *
tiles=[]
for j in (7,10):
 with open(f'assets/action{j}.bin','rb') as f:
  for k in range(250):
   size,x,y,w,mx,my=struct.unpack('>6i',f.read(24));data=f.read(size)
   if k not in (15,40,60,79,96,120,145,170,190,210):continue
   im=cv.imdecode(np.frombuffer(data,np.uint8),1)
   b=cv.resize(im,(132,231));r=round(w*1.8)
   a=cv.resize(cv.getRectSubPix(im,(r,r),(float(mx),float(my-w*.2))),(132,132));tiles.append(np.vstack([a,b]))
cv.imwrite('source_turns.jpg',np.vstack([np.hstack(tiles[:10]),np.hstack(tiles[10:])]))
