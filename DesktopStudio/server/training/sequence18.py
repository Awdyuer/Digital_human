"""256px native face crops and 9 consecutive frames per training sequence.

Developer-only code. All sources and assets are local to the workstation.
"""
from pathlib import Path
import json
import sys
import numpy as np

STUDIO=Path(__file__).resolve().parents[2]
ROOT=STUDIO.parent
OUT=STUDIO/'review18'/'training'
CACHE=OUT/'native'
SIZE=256
LENGTH=9
EXTRA=(2,3,5,6,8,9,10)


def pairs(start,end,lag,frames,steps):
    # cuts.json stores time in 25Hz units; the sources actually run at 24Hz.
    # Never duplicate images to match a fractional 25/24 rate.
    ids=np.arange(frames)
    center=np.rint(ids*(50/24)+lag*2).astype(int)
    allowed=(center-20>=max(2*start,0))&(center+20<=min(steps,2*end))
    return ids[allowed],center[allowed]


def windows(lo,hi,disjoint):
    return list(range(lo,hi-LENGTH+1,LENGTH if disjoint else 1))


def agreement(pred,observed):
    """Offset in 25 Hz steps. Positive means the sound lags the image."""
    def norm(a):
        return (a-a.mean(0))/(a.std(0)+1.e-5)
    x=norm(pred[14:-14])
    scores=np.asarray([(x*norm(observed[14-i:len(observed)-14-i])).mean()
                       for i in range(-12,13)])
    k=int(scores.argmax())
    return k-12,float(scores[k]),float(scores[12])


def files():
    for i in EXTRA:
        yield f'C{i:02}',ROOT/f'女主播_H3_模板广场版_{i:02}.mp4'
    for i in range(1,21):
        yield f'M{i:02}',ROOT/f'lab614/raw/M{i:02}.mp4'


def extract(entry):
    import hashlib,subprocess
    import cv2 as cv
    import mediapipe as mp
    key,path=entry
    dst=CACHE/key
    dst.mkdir(exist_ok=True,parents=True)
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    if (dst/'source.txt').exists() and (dst/'source.txt').read_text()==sha:
        return
    stream=cv.VideoCapture(str(path))
    assert (stream.get(3),stream.get(4),stream.get(5))==(768,1344,24)
    n=int(stream.get(7))
    ff=ROOT/'.offline/bin/ffmpeg.exe'
    samples=np.frombuffer(subprocess.check_output([str(ff),'-loglevel','error','-i',str(path),
          '-ar','16000','-ac','1','-f','f32le','-']),'<f4')
    np.save(dst/'wave.npy',samples)
    frames=np.lib.format.open_memmap(dst/'frames.npy','w+',dtype=np.uint8,shape=(n,SIZE,SIZE,3))
    pose=[]
    inner=[78,191,80,81,82,13,312,311,310,415,308,324,318,402,317,14,87,178,88,95]
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True,min_detection_confidence=.38) as mesh:
        for k in range(n):
            ok,img=stream.read()
            assert ok,(key,k)
            res=mesh.process(cv.cvtColor(img,cv.COLOR_BGR2RGB))
            if not res.multi_face_landmarks:
                raise ValueError(f'Face missing {key} {k}')
            lm=np.float32([(p.x*768,p.y*1344) for p in res.multi_face_landmarks[0].landmark])
            eye=lm[263]-lm[33]
            span=1.54*np.linalg.norm(eye)
            axis=eye/np.linalg.norm(eye)
            rot=np.float32([axis,[-axis[1],axis[0]]])
            mid=(lm[13]+lm[14])/2
            center=(lm[33]+lm[263])/2
            uv=(lm-mid)@rot.T/span
            yaw,pitch=(lm[1]-center)@rot.T/span
            gap=uv[14,1]-uv[13,1]
            width=uv[291,0]-uv[61,0]
            pose.append([span,gap,width,yaw,pitch,-uv[2,1],uv[152,1]-uv[2,1],
                         .5*(uv[61,1]+uv[291,1]),*uv[inner].ravel()])
            # Rotate at full source resolution before decimating. Pixel
            # centres match face_pose.canonical, including its half pixel.
            m=max(SIZE,round(span*144/152))
            step=span*144/(152*m)
            mat=rot.T*step
            origin=mid-mat@np.float32([m*.5-.5,m*49.2/144-.5])
            tile=cv.warpAffine(img,np.column_stack([mat,origin]),(m,m),
                    flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
            frames[k]=cv.resize(tile,(SIZE,SIZE),interpolation=cv.INTER_AREA)
    stream.release()
    frames.flush()
    pose=np.float32(pose)
    assert np.isfinite(pose).all()
    np.save(dst/'pose.npy',pose)
    (dst/'source.txt').write_text(sha)
    print(key,n,np.round(np.percentile(pose[:,0],[0,50,100])).astype(int),flush=True)


def cache():
    from concurrent.futures import ThreadPoolExecutor
    import cv2 as cv
    sys.path.insert(0,str(ROOT/'.offline/reviewmp'))
    import mediapipe
    cv.setNumThreads(1)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(extract,files()))


if __name__=='__main__':
    cache()
