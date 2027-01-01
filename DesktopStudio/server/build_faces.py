"""Build 24 Hz floating point tracks. This tool is never imported in production."""
from pathlib import Path
import hashlib
import os
import struct
import json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'review17'/'tracks'
ACTIONS=(*range(7,11),*range(6),*range(11,19))
SOURCE=ROOT.parent/'小羽_脸部基准重制'/'候选底片'
VERSION='eyes-nose-seam-chin-corners-1'

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def read_frames(path):
    with path.open('rb') as src:
        for _ in range(240):
            n,_,_,w,x,y=struct.unpack('>6i',src.read(24))
            yield src.read(n),w,x,y

def seam_samples(path,lip_path):
    """Estimate the visible closed lip seam near each corner, independent of the eye fit."""
    import cv2 as cv
    lips=np.fromfile(lip_path,'>f4').reshape(240,42)
    residual=[]
    for i,(jpg,w,x,y) in enumerate(read_frames(path)):
        if i%5:continue
        im=cv.imdecode(np.frombuffer(jpg,'uint8'),cv.IMREAD_COLOR)
        p=lips[i]
        corners=[]
        for k in (0,20):
            cx=round(x+w*float(p[k]));cy=round(y+w*float(p[k+1]))
            r=round(.04*w);h=round(.044*w)
            yy,xx=np.mgrid[cy-h:cy+h+1,cx-r:cx+r+1]
            light=im[yy,xx].mean(2)
            if np.ptp(light)<32:break
            weight=np.maximum(0,light.min()+40-light)**3
            corners.append([(weight*xy).sum()/weight.sum() for xy in (xx,yy)])
        if len(corners)==2:
            dx,dy=np.subtract(corners[1],corners[0])
            residual.append(round(float(np.arctan2(dy,dx)-np.arctan2(p[21]-p[1],p[20]-p[0])),6))
    return residual

def extract(a,path,video):
    # Only the four replacement takes have original closed-mouth footage.
    # For the legacy sets detect the actual JPEG frames used by the renderer.
    from build_actions import cv,mp,av,detect_face
    points=[]
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True,min_detection_confidence=.4) as mesh:
        if video:
            with av.open(str(video)) as clip:
                assert clip.streams.video[0].average_rate==24
                for frame in clip.decode(video=0):
                    b=cv.resize(frame.to_ndarray(format='bgr24'),(720,1260),interpolation=cv.INTER_AREA)
                    points.append(detect_face(mesh,b,{7:478,8:236}.get(a,360))[:,:2])
        else:
            for jpg,w,x,y in read_frames(path):
                b=cv.imdecode(np.frombuffer(jpg,'uint8'),cv.IMREAD_COLOR)
                s=min(720,round(w*2.65))
                l=int(np.clip(x-s//2,0,720-s));top=int(np.clip(y-.67*s,0,1260-s))
                res=mesh.process(cv.cvtColor(b[top:top+s,l:l+s],cv.COLOR_BGR2RGB))
                if not res.multi_face_landmarks:
                    points.append(np.full((468,2),np.nan))
                else:
                    points.append([(p.x*s+l,p.y*s+top) for p in res.multi_face_landmarks[0].landmark])
    raw=np.array(points,'f')
    assert raw.shape==(240,468,2)
    track=raw[:,[33,263,2,13,152,61,291]].copy()
    track[:,3]=raw[:,[13,14]].mean(1)
    ok=np.flatnonzero(np.isfinite(track).all((1,2)))
    if len(ok)<230 or np.diff(ok).max()>5:
        raise ValueError(f'Insufficient face samples for action {a}: {len(ok)}')
    for lane in track.reshape(240,-1).T:
        lane[:]=np.interp(np.arange(240),ok,lane[ok])
    if not ((track[:,1,0]-track[:,0,0]>30)&(track[:,2,1]<track[:,4,1])).all():
        raise ValueError(f'Invalid geometry for action {a}')
    return track,int(len(ok))

def build(assets,force=False):
    CACHE.mkdir(exist_ok=True,parents=True)
    records=json.loads((assets/'actions12.json').read_text('utf8'))
    index=CACHE/'faces.json'
    results=json.loads(index.read_text('utf8')) if index.exists() else {}
    for a in ACTIONS:
        name=str(a)
        path=assets/f'action{a}.bin'
        video=SOURCE/records[name]['file'] if name in records else None
        if video and not video.is_file():video=None
        key=VERSION+':'+digest(path)+(':'+digest(video) if video else '')
        dst=CACHE/f'face{a}.npy'
        record=results.get(name,{})
        if not force and dst.exists() and record.get('source')==key and record.get('hash')==digest(dst):
            if name in records and 'seam' not in record:
                record['seam']=seam_samples(path,assets/f'lip{a}.dat')
                index.write_text(json.dumps(results,indent=2),'utf8')
            continue
        track,found=extract(a,path,video)
        tmp=dst.with_suffix('.new.npy')
        np.save(tmp,track)
        os.replace(tmp,dst)
        results[name]={'source':key,'detected':found,'hash':digest(dst)}
        if name in records:
            results[name]['seam']=seam_samples(path,assets/f'lip{a}.dat')
        index.write_text(json.dumps(results,indent=2),'utf8')
        print(f'face {a}: {found}/240',flush=True)
    return CACHE

# The pose used at runtime must come from the exact JPEG being drawn. A
# slightly different camera crop can move the two peaks by several pixels.
MESH_IDS=[61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146,
          2,164,98,327,13,14,152,205,425,1,33,263]
MESH_CACHE=ROOT/'review20'/'mesh'


def repair_mesh(raw):
    ok=np.flatnonzero(np.isfinite(raw).all(axis=(1,2)))
    if len(ok)<230 or max(np.diff(np.r_[-1,ok,len(raw)]))>5:
        raise ValueError(f'Insufficient mesh coverage {len(ok)}/{len(raw)}')
    fixed=raw.copy()
    for col in fixed.reshape(len(raw),-1).T:
        col[:]=np.interp(np.arange(len(raw)),ok,col[ok])
    return fixed


def mesh_track(path,track):
    import cv2 as cv
    import mediapipe as mp
    points=np.full((240,len(MESH_IDS),3),np.nan,'f')
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True,refine_landmarks=True,
                                         min_detection_confidence=.4) as detector:
        for i,(jpg,w,x,y) in enumerate(read_frames(path)):
            im=cv.imdecode(np.frombuffer(jpg,'uint8'),cv.IMREAD_COLOR)
            for ratio in (1.63,2.32):
                side=min(720,int(round(w*ratio)))
                l=int(np.clip(x-side//2,0,720-side))
                t=int(np.clip(y-.645*side,0,1260-side))
                result=detector.process(cv.cvtColor(im[t:t+side,l:l+side],cv.COLOR_BGR2RGB))
                if not result.multi_face_landmarks:continue
                lm=result.multi_face_landmarks[0].landmark
                xyz=np.float32([(lm[j].x*side+l,lm[j].y*side+t,lm[j].z*side) for j in MESH_IDS])
                # Reject wrong faces before filling a short gap in time.
                if np.linalg.norm(xyz[20,:2]-track[i,2])>.055*w:continue
                if not .17*w<xyz[10,0]-xyz[0,0]<.56*w:continue
                points[i]=xyz
                break
    n=int(np.isfinite(points).all((1,2)).sum())
    return repair_mesh(points),n


def meshes(assets,force=False):
    import sys
    import cv2 as cv
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0,str(ROOT.parent/'.offline/reviewmp'))
    cv.setNumThreads(1)
    MESH_CACHE.mkdir(parents=True,exist_ok=True)
    index=MESH_CACHE/'meshes.json'
    entries=json.loads(index.read_bytes()) if index.exists() else {}
    def one(a):
        source=assets/f'action{a}.bin'
        track=assets/f'face{a}.npy'
        key='refined-xyz-1:'+digest(source)+':'+digest(track)
        path=MESH_CACHE/f'mesh{a}.npy'
        old=entries.get(str(a),{})
        if not force and old.get('source')==key and path.is_file() and old.get('hash')==digest(path):
            return str(a),old
        points,found=mesh_track(source,np.load(track,allow_pickle=False))
        temp=path.with_suffix('.new.npy')
        np.save(temp,points)
        os.replace(temp,path)
        print(f'3D mesh {a}: {found}/240',flush=True)
        return str(a),dict(source=key,hash=digest(path),detected=found,ids=MESH_IDS)
    with ThreadPoolExecutor(3) as pool:
        records=dict(pool.map(one,ACTIONS))
    index.write_text(json.dumps(records,indent=2),'utf8')
    return MESH_CACHE


if __name__=='__main__':
    import sys
    if '--mesh' in sys.argv:meshes(Path(sys.argv[1])/'assets')
    else:build(Path(sys.argv[1])/'assets')
