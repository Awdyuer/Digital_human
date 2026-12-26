"""Re-crop XiaoYu's native 24 Hz source at 192. Preserve video-wise splits."""
from pathlib import Path
import json
import cv2 as cv
import numpy as np

STUDIO=Path(__file__).resolve().parents[2]
LAB=STUDIO.parent/'lab614'
OUT=STUDIO/'review15'
CUTS=STUDIO.parent/'lab616/cuts.json'
SIZE=192

def main():
    cv.setNumThreads(2)
    OUT.mkdir(exist_ok=True)
    parts=json.loads(CUTS.read_text('utf8'))
    groups={}
    for r in parts:
        if r['role']=='reject': continue
        groups.setdefault(r['id'],[]).append(r)
    spans=[]; offset=0
    total=sum(r['end']-r['start'] for rr in groups.values() for r in rr)
    rgb=np.lib.format.open_memmap(OUT/'roi.npy','w+',dtype=np.uint8,shape=(total,SIZE,SIZE,3))
    code=np.lib.format.open_memmap(OUT/'features.npy','w+',dtype=np.float32,shape=(total,2,1024))
    pose=np.empty((total,6),dtype=np.float32)
    for key,rr in groups.items():
        assert len({x['role'] for x in rr})==1
        lm=np.load(LAB/'qc'/(key+'.npy'))
        audio=np.load(LAB/'qc'/(key+'h.npy'))
        movie=cv.VideoCapture(str(LAB/'raw'/(key+'.mp4')))
        assert movie.isOpened() and (movie.get(3),movie.get(4),movie.get(5))==(768,1344,24)
        idx=-1
        for r in rr:
            a,b=r['start'],r['end']
            ids=np.rint((np.arange(a,b)-r['lag'])*24/25).astype(int)
            assert ids[0]>=0 and ids[-1]<len(lm) and np.isfinite(lm[ids]).all()
            for j,i in enumerate(ids):
                while idx<i:
                    ok,frame=movie.read()
                    assert ok
                    idx+=1
                assert i==idx
                mx,my,w=lm[i,:3]
                size=round(w*1.54)
                assert size>=202
                patch=cv.getRectSubPix(frame,(size,size),(float(mx),float(my+.15*size)))
                # 192 * 152/144 is not an integer. Preserve the same subpixel origin.
                raw=cv.resize(patch,(202,202),interpolation=cv.INTER_AREA)
                rgb[offset+j]=raw[5:-5,5:-5]
            code[offset:offset+b-a]=audio[a:b]
            pose[offset:offset+b-a]=lm[ids]
            spans.append({**r,'lo':offset,'hi':offset+b-a})
            offset+=b-a
        movie.release()
        print(key,rr[0]['role'],offset,flush=True)
    assert offset==total and np.isfinite(code).all()
    rgb.flush();code.flush()
    np.save(OUT/'pose.npy',pose)
    (OUT/'spans.json').write_text(json.dumps(spans,indent=2),'utf8')

if __name__=='__main__':main()

