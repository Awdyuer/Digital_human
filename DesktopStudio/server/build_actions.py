"""Build the four 24 Hz CPU motion packs from the reviewed silent takes.

Developer step only. Production never imports MediaPipe or PyAV.
"""
from pathlib import Path
import hashlib
import json
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
import cv2 as cv
import numpy as np
import av

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT/'小羽_脸部基准重制'
CACHE = ROOT/'DesktopStudio/review12/pack'
ACTIONS = (7, 8, 9, 10)
RING = [61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146]
EYES = [33,133,362,263,159,145,386,374]
sys.path.insert(0, str(ROOT/'.offline/reviewmp'))
import mediapipe as mp

cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)
YY, XX = np.mgrid[0:80, 0:46].astype('f')
XX *= 359/45
YY *= 629/79


def smooth(t, sigma=1.05):
    shape = t.shape
    return cv.GaussianBlur(t.reshape(len(t),-1), (1,7), 0, sigmaY=sigma,
                           borderType=cv.BORDER_REPLICATE).reshape(shape)


def matte(b):
    # Neutral seamless wall, with separate illumination samples on each row.
    c = cv.resize(b, (360,630), interpolation=cv.INTER_AREA).astype('f')
    edges = np.stack([np.median(c[:, :10],1),np.median(c[:, -10:],1)],1)
    u = np.linspace(0.,1.,360,dtype='f')[None,:,None]
    delta = c - (edges[:,0:1]*(1-u) + edges[:,1:2]*u)
    blue, green, red = cv.split(delta)
    dist = np.maximum.reduce([-green,abs(blue-green)*3,abs(red-green)*2.8,abs(red-blue)*1.9])
    fg = (dist>24).astype('uint8')
    fg[455:] = (c[455:,:,1] < 109)
    fg = cv.morphologyEx(fg,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
    n, labels, stats, _ = cv.connectedComponentsWithStats(fg)
    fg = (labels == 1+stats[1:,4].argmax()).astype('uint8')
    for co in cv.findContours(fg,cv.RETR_CCOMP,cv.CHAIN_APPROX_SIMPLE)[0]:
        if cv.contourArea(co)<300:
            cv.drawContours(fg,[co],0,1,-1)
    assert .07 < fg.mean() < .55
    return cv.GaussianBlur(fg*255,(5,5),.85)


def flow(alg, src, dst):
    field = alg.calc(src,dst,None)
    v = cv.remap(field,XX,YY,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    v[[0,-1],:,:] = 0
    v[:,[0,-1],:] = 0
    return np.rint(np.clip(v*8,-127,127)).astype('i1').tobytes()


def detect_face(model, im, cx):
    # The fixed-camera takes stay on their own third, never use the old actor's ROI.
    x = int(np.clip(cx-169,0,382))
    crop = im[60:398,x:x+338]
    faces = model.process(cv.cvtColor(crop,cv.COLOR_BGR2RGB)).multi_face_landmarks
    if not faces:
        return np.full((468,3),np.nan,'f')
    return np.asarray([(p.x*338+x,p.y*338+60,p.z*338) for p in faces[0].landmark],'f')


def detect_hands(model, im, dst):
    found = model.process(cv.cvtColor(im[270:855],cv.COLOR_BGR2RGB))
    pts = [np.array([(p.x*720,p.y*585+270) for p in h.landmark])
           for h in found.multi_hand_landmarks or []]
    valid = sorted((p for p in pts if 300<p[9,1]<800),key=lambda p:p[9,0])
    if len(valid)==2 and np.linalg.norm(valid[0][9]-valid[1][9])>20:
        dst[:] = valid
    elif valid:
        dst[int(valid[0][9,0]>360)] = valid[0]


def track_initial(v, jpgs):
    # Overlapping wrists can hide the second hand during the initial hold.
    # Track visible features back from the first confident two-hand detection.
    for side in range(2):
        good = np.flatnonzero(v[:,side,0,0]>0)
        if not len(good) or not 0<good[0]<=32:
            continue
        def gray(k):
            return cv.imdecode(np.frombuffer(jpgs[k],np.uint8),0)
        prev = gray(good[0])
        for k in range(good[0]-1,-1,-1):
            b = gray(k)
            pts = v[k+1,side]
            tracked, status, err = cv.calcOpticalFlowPyrLK(prev,b,pts,None,winSize=(25,25),maxLevel=2)
            valid = (status[:,0]>0)&(err[:,0]<12)
            if valid.sum()<10:
                break
            shift = np.median((tracked-pts)[valid],axis=0)
            if np.linalg.norm(shift)>10:
                break
            v[k,side] = pts+shift
            prev = b


def filter_hands(v):
    for side in range(2):
        p = v[:,side]
        good = np.flatnonzero(p[:,0,0]>0)
        for i,j in zip(good,good[1:]):
            if j-i<=10 and np.linalg.norm(p[i,9]-p[j,9])<110:
                p[i:j] = np.linspace(p[i],p[j],j-i,endpoint=False)
        # Smooth only uninterrupted valid runs. Never bridge a lost hand.
        use = np.flatnonzero(p[:,0,0]>0)
        for idx in np.split(use, np.flatnonzero((np.diff(use)>1) |
                     (np.linalg.norm(np.diff(p[use,9],axis=0),axis=1)>65))+1):
            if len(idx)>2:
                p[idx] = smooth(p[idx],.85)
    return v


def pack(action):
    code = f'A{action-6:02d}'
    path, = (SOURCES/'候选底片').glob(code+'_*.mp4')
    points, jpgs = [], []
    hands = np.zeros((240,2,21,2),'f')
    alg = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_FAST)
    alg.setFinestScale(1)
    with av.open(str(path)) as c, \
         mp.solutions.face_mesh.FaceMesh(static_image_mode=True,min_detection_confidence=.4) as mesh, \
         mp.solutions.hands.Hands(max_num_hands=2,min_detection_confidence=.36,min_tracking_confidence=.44) as tracker, \
         (CACHE/f'matte{action}.bin').open('wb') as masks, \
         (CACHE/f'warp{action}.bin').open('wb') as warps:
        assert not c.streams.audio and c.streams.video[0].average_rate==24
        for i, frame in enumerate(c.decode(video=0)):
            assert abs(frame.time-i/24)<.0001
            b = cv.resize(frame.to_ndarray(format='bgr24'),(720,1260),interpolation=cv.INTER_AREA)
            points.append(detect_face(mesh,b,{7:478,8:236}.get(action,360)))
            detect_hands(tracker,b,hands[i])
            mask = cv.imencode('.jpg',matte(b),[1,96])[1].tobytes()
            masks.write(struct.pack('>i',len(mask))+mask)
            gray = cv.resize(cv.cvtColor(b,cv.COLOR_BGR2GRAY),(360,630),interpolation=cv.INTER_AREA)
            if i:
                warps.write(flow(alg,previous,gray)+flow(alg,gray,previous))
            previous = gray
            jpgs.append(cv.imencode('.jpg',b,[1,95])[1].tobytes())
    assert len(points)==240
    raw = np.array(points)
    ok = np.flatnonzero(np.isfinite(raw).all(axis=(1,2)))
    assert len(ok)>=237 and np.diff(ok).max()<=3, (code,len(ok))
    for j in np.setdiff1d(np.arange(240),ok):
        raw[j] = np.mean(raw[ok[np.argsort(abs(ok-j))[:2]]],axis=0)
    pts = smooth(raw,.8)
    eyes = pts[:,263]-pts[:,33]
    span = np.linalg.norm(eyes[:,:2],axis=1)
    yaw = np.arctan2(eyes[:,2],span)
    width = np.rint(smooth(span[:,None]*1.54,1.25).ravel()).astype(int)
    mouth = np.rint(pts[:,[13,14],:2].mean(1)).astype(int)
    drift = np.linalg.norm(mouth-raw[:,[13,14],:2].mean(1),axis=1)
    assert drift.max()<4 and width.min()>60 and width.max()<220
    rel = (pts[:,:,:2]-mouth[:,None,:])/width[:,None,None]
    lips = np.column_stack((rel[:,RING].reshape(240,40),yaw,rel[:,2,1]))
    assert np.isfinite(lips).all() and (lips[:,20]-lips[:,0]).min()>.15
    lips.astype('>f4').tofile(CACHE/f'lip{action}.dat')
    np.save(CACHE/f'eyes{action}.npy',pts[:,EYES,:2])
    counts = (hands[:,:,0,0]>0).sum(0).tolist()
    track_initial(hands,jpgs)
    filtered = filter_hands(hands)
    np.save(CACHE/f'hands{action}.npy',filtered)
    gap = np.linalg.norm(pts[:,13,:2]-pts[:,14,:2],axis=1)/span
    neutral = int(np.argmin(gap+.1*abs(yaw)+.002*(np.arange(240)/240)))
    with (CACHE/f'action{action}.bin').open('wb') as dest:
        for k,(w,(mx,my),jpg) in enumerate(zip(width,mouth,jpgs)):
            left = round(mx-w*(.5+np.clip(yaw[k]*.46,-.18,.18)))
            top = round(my-w*.35)
            assert 0<=left<=720-w and 0<=top<=1260-w
            payload = struct.pack('>6i',len(jpg),left,top,w,mx,my)+jpg
            dest.write(payload)
            if k==neutral:
                (CACHE/f'rest{action}.bin').write_bytes(payload)
            if k==120:
                b=cv.imdecode(np.frombuffer(jpg,np.uint8),1)
                (CACHE/f'pose{action}.jpg').write_bytes(cv.imencode('.jpg',cv.resize(b,(144,252),interpolation=cv.INTER_AREA))[1].tobytes())
    result = dict(code=code, file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  frames=len(pts), faces=len(ok), neutral=neutral, max_drift=round(float(drift.max()),2),
                  raw_hand_frames=counts, hand_frames=(filtered[:,:,0,0]>0).sum(0).tolist(),
                  yaw=np.round(np.percentile(yaw,[0,50,100]),3).tolist(),
                  max_gap=round(float(gap.max()),4))
    print(action,result,flush=True)
    return result


def build_blink():
    # Two real blinks from the same reference-based A01 take. Keep only the
    # eye strips. Neither its talking mouth nor its soundtrack enters the pack.
    patches = []
    anchors = []
    centers = (96,292)
    with av.open(str(SOURCES/'A01.mp4')) as c, mp.solutions.face_mesh.FaceMesh(
            static_image_mode=True,min_detection_confidence=.4) as mesh:
        for i, frame in enumerate(c.decode(video=0)):
            if min(abs(i-k) for k in centers)>4:
                continue
            im = frame.to_ndarray(format='bgr24')
            p = detect_face(mesh,im,370)[EYES[:4],:2]
            assert np.isfinite(p).all()
            x,y = np.rint(p.mean(0)).astype(int)
            anchors.append(p-[x-74,y-32])
            patches.append(im[y-32:y+32,x-74:x+74].copy())
    np.savez_compressed(CACHE/'blink12.npz',frames=np.array(patches).reshape(2,9,64,148,3),
                        corners=np.array(anchors,'f').reshape(2,9,4,2))


def build():
    CACHE.mkdir(exist_ok=True,parents=True)
    build_blink()
    with ThreadPoolExecutor(2) as pool:
        records = dict(zip(ACTIONS,pool.map(pack,ACTIONS)))
    (CACHE/'actions12.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),'utf8')


if __name__=='__main__':
    build()
