from pathlib import Path
import struct,cv2,shutil
backup=Path('build/actions04');backup.mkdir(exist_ok=True)
for i in range(6):
 path=Path(f'assets/action{i}.bin')
 old=backup/path.name
 if not old.exists():shutil.copyfile(path,old)
 c=cv2.VideoCapture(f'motions/{i}.mp4')
 last=-1
 with old.open('rb') as meta,path.with_suffix('.tmp').open('wb') as out:
  for k in range(250):
   size,*roi=struct.unpack('>6i',meta.read(24))
   meta.seek(size,1)
   n=round(k*24/25)
   if n!=last:
    ok,img=c.read()
    assert ok and img.shape[:2]==(1344,768)
    last=n
    jpg=cv2.imencode('.jpg',cv2.resize(img,(720,1260),interpolation=cv2.INTER_AREA),[1,92])[1].tobytes()
   out.write(struct.pack('>6i',len(jpg),*[round(t*5/3) for t in roi])+jpg)
 path.with_suffix('.tmp').replace(path)
 print(i,path.stat().st_size)
