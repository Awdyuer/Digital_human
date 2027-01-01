"""Re-annotate the accepted native frames in their original 256 training axes.

MediaPipe is a workstation-only teacher. No capture, internet or inference
dependency is added to the render service. Never recenter the refined points.
"""
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from sequence18 import OUT as BASE, STUDIO, ROOT, files

OUT=STUDIO/'review20'/'training'
OUTER=[61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146]
INNER=[78,191,80,81,82,13,312,311,310,415,308,324,318,402,317,14,87,178,88,95]
EXTRA=[2,98,327,1,164,152,33,263,205,425]
ORDER=OUTER+INNER+EXTRA
FLIP=np.concatenate([(10-np.arange(20))%20,20+(10-np.arange(20))%20])
LENGTH=11


def accept_calibration(trial,base):
    """Predefined validation gate for a short aperture calibration pass."""
    for group in ('front','side'):
        a,b=trial[group],base[group]
        if any(not a[k]<=b[k]+d for k,d in
               [('cupid',.075),('corners',.055),('shape_velocity',.02),('aperture',.024)]):
            return False
    return (trial['score']<=base['score']*1.006 and
            trial['front']['aperture']<base['front']['aperture']-.012)


def contact_score(q):
    # Always compare the same appearance/geometry score. New terms measure
    # actual upper-to-lower inner contour distance in the target crop.
    return q['score']+.002*sum(q[k]['aperture']+q[k]['inner_gap']+.55*q[k]['gap_speed']
                               for k in ('front','side'))


def accept_contact(trial,base):
    """Gate a separate release model only on the dedicated validation videos."""
    tolerances=dict(cupid=.045,corners=.04,shape_velocity=.015,lips=.085,enamel=.14,
                    inner_gap=.028,gap_speed=.032,aperture=.036)
    for group in ('front','side'):
        for k,d in tolerances.items():
            v=trial[group][k]
            if not 0.<=v<=base[group][k]+d:return False
    def change(k):
        return sum(trial[g][k]-base[g][k] for g in ('front','side'))*.5
    return (0.<=trial['score']<=base['score']*1.005 and
            change('inner_gap')<-.020 and change('aperture')<-.008 and
            contact_score(trial)<contact_score(base))


def sequences(spans,pose):
    groups(spans)
    roles={'train':[],'val':[],'test':[]}
    references={}
    for cut in spans:
        lo,hi,role=cut['lo'],cut['hi'],cut['role']
        k=np.arange(lo,hi)
        for i in range(lo,hi-LENGTH+1,1 if role=='train' else LENGTH):
            mid=i+LENGTH//2
            cost=abs(pose[k,3]-pose[mid,3])+.42*abs(pose[k,4]-pose[mid,4])
            cost+=.39*np.maximum(pose[k,1]-.007,0)
            cost[(k>i-10)&(k<i+LENGTH+9)]=np.inf
            if np.isfinite(cost).sum()<4:continue
            references[i]=k[cost.argsort()[:4]]
            roles[role].append(i)
    return roles,references


def balanced(train,pose,epoch,rng):
    train=np.asarray(train)
    yaw=pose[train+LENGTH//2,3]
    front=train[abs(yaw)<=.047]
    left=train[yaw<-.047]
    right=train[yaw>.047]
    if not len(left) or not len(right):
        raise ValueError('both turn directions required')
    # One of eight starting phases per pass, plus a separate pool of
    # profiles. Bound repetitions of rare left views. Mirror whole clips.
    side=rng.permutation(np.r_[left,right])
    front=front[epoch%8::8]
    subset=side[:min(len(side),round(.54*len(front)))]
    return rng.permutation(np.r_[front,subset])


def project(raw, refined):
    eye=raw[263,:2]-raw[33,:2]
    length=np.linalg.norm(eye)
    if not np.isfinite(length) or length<1.:
        raise ValueError('invalid eyes')
    x,y=eye/length
    origin=(raw[13,:2]+raw[14,:2])*.5
    uv=(refined[:,:2]-origin)@np.array([[x,-y],[y,x]])/(1.54*length)
    return np.column_stack((uv,(refined[:,2:]/(1.54*length)))).astype('f')


def mirror(labels):
    result=labels[...,FLIP,:].copy()
    result[...,0]*=-1
    return result


def groups(spans):
    roles={};bins={'train':[],'val':[],'test':[]}
    last=0
    for cut in spans:
        key,split=cut['id'],cut['role']
        if cut['lo']!=last or cut['hi']<=last or roles.setdefault(key,split)!=split:
            raise ValueError(f'overlapping, missing or mixed split for {key}')
        bins[split].extend(range(last,cut['hi']))
        last=cut['hi']
    return {key:np.asarray(ids,dtype='int64') for key,ids in bins.items()}


def annotate(args):
    import cv2 as cv
    import mediapipe as mp
    key,path,parts=args
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if any(r['source']!=digest for r in parts):
        raise ValueError(f'changed training video {key}')
    wanted=np.concatenate([np.arange(s['first'],s['first']+s['hi']-s['lo']) for s in parts])
    if not np.all(np.diff(wanted)>0):
        raise ValueError(f'overlapping native frames {key}')
    f=OUT/'annotations'/(key+'.npz')
    if f.exists():
        with np.load(f) as a:
            if (str(a['digest'])==digest and np.array_equal(a['wanted'],wanted) and
                    np.array_equal(a['order'],ORDER)):
                return a['landmarks']
    video=cv.VideoCapture(str(path))
    if (video.get(3),video.get(4),video.get(5))!=(768.,1344.,24.):
        raise ValueError(f'unexpected source geometry for {key}')
    pose=np.load(BASE/'native'/key/'pose.npy')
    rows=[]
    def face(model,img):
        result=model.process(img)
        if not result.multi_face_landmarks:raise ValueError(f'missing annotation {key} {k}')
        return np.float32([(p.x*768,p.y*1344,p.z*768) for p in result.multi_face_landmarks[0].landmark])
    mesh=mp.solutions.face_mesh.FaceMesh
    with mesh(static_image_mode=True,min_detection_confidence=.38) as old, \
            mesh(static_image_mode=True,min_detection_confidence=.38,refine_landmarks=True) as precise:
        wanted_set=set(wanted)
        for k in range(max(wanted)+1):
            if not video.grab():raise ValueError(f'decode {key} {k}')
            if k not in wanted_set:continue
            ok,bgr=video.retrieve()
            if not ok:raise ValueError(f'retrieve {key} {k}')
            rgb=cv.cvtColor(bgr,cv.COLOR_BGR2RGB)
            raw=face(old,rgb)
            check=project(raw,raw[INNER])
            if abs(check[:,:2].ravel()-pose[k,8:]).max()>.0006:
                raise ValueError(f'misaligned native cache {key} {k}')
            rows.append(project(raw,face(precise,rgb)[ORDER]))
    video.release()
    lm=np.stack(rows)
    if not np.isfinite(lm).all():raise ValueError(f'bad coordinates for {key}')
    tmp=f.with_suffix('.tmp.npz')
    np.savez(tmp,landmarks=lm,digest=digest,order=ORDER,wanted=wanted)
    os.replace(tmp,f)
    print(key,len(lm),'annotated',flush=True)
    return lm


def main():
    sys.path.insert(0,str(ROOT/'.offline/reviewmp'))
    import cv2 as cv
    import mediapipe
    cv.setNumThreads(1)
    spans=json.loads((BASE/'spans.json').read_bytes())
    part=groups(spans)
    (OUT/'annotations').mkdir(parents=True,exist_ok=True)
    paths=dict(files())
    keys=list(dict.fromkeys(s['id'] for s in spans))
    parts={key:[s for s in spans if s['id']==key] for key in keys}
    with ThreadPoolExecutor(max_workers=3) as pool:
        table=list(pool.map(annotate,[(k,paths[k],parts[k]) for k in keys]))
    arr=np.empty((spans[-1]['hi'],len(ORDER),3),dtype='f')
    for key,table_rows in zip(keys,table):
        j=0
        for span in parts[key]:
            n=span['hi']-span['lo']
            arr[span['lo']:span['hi']]=table_rows[j:j+n]
            j+=n
    np.save(OUT/'landmarks.npy',arr)
    print('ready',arr.shape,{k:len(v) for k,v in part.items()},flush=True)


if __name__=='__main__':main()
