"""CPU registration for a complete take. Angles are radians in image coordinates."""
from functools import lru_cache
import json
import struct
import cv2 as cv
import numpy as np
from engine import A, offsets, smooth

# Pose entries up through 41 retain the old source contour, yaw and nose.
ROLL, LEFT, RIGHT, CHIN, TRUST = range(42,47)
# Displacements are in units of face span in the local axes, never screen px.
SOURCE_JAW, SOURCE_SEAM, SOURCE_WIDTH = range(47,50)
MESH=50
NEUTRAL={0:232,1:34,2:238,3:212,4:239,5:239,
         11:51,12:118,13:238,14:0,15:107,16:99,17:113,18:0}

def seam_bias(samples):
    """Use a bounded, constant bias only on reliable closed-mouth takes."""
    if len(samples)<12:return 0.
    med=np.median(samples)
    mad=np.median(np.abs(np.asarray(samples)-med))
    if not np.isfinite(mad) or mad>.013:return 0.
    return float(.60*np.clip(med,-.012,.012))

def stabilize(points,unit):
    """Zero-phase denoising at 24 Hz. Reject single-frame reversals, preserve ramps."""
    x=np.ascontiguousarray(points,dtype='f').reshape(len(points),-1)
    prev,after=x[:-2],x[2:]
    mid=.5*(prev+after)
    delta=np.linalg.norm(x[1:-1]-mid,axis=1)
    travel=np.linalg.norm(after-prev,axis=1)
    isolated=smooth((delta-.55*travel-1.4*unit)/(1.8*unit))
    y=x.copy()
    y[1:-1]+=isolated[:,None]*(mid-x[1:-1])
    def blur(sigma):
        return cv.GaussianBlur(y,(1,7),0,sigmaY=sigma,borderType=cv.BORDER_REPLICATE)
    low=blur(1.04)
    speed=np.linalg.norm(np.gradient(low,axis=0),axis=1)
    active=smooth((speed/unit-.12)/.82)[:,None]
    return (low+active*(blur(.59)-low)).reshape(points.shape)

def canonical(image,x,y,span,angle,n):
    """Sample in face axes. Exactly the inverse of LipBlend's final UV transform."""
    step=span/(152*n/144)
    c,s=step*np.cos(angle),step*np.sin(angle)
    u,v=(n-1)*.5,49.2*n/144-.5
    mat=np.float32([[c,-s,x-c*u+s*v],[s,c,y-s*u-c*v]])
    return cv.warpAffine(image,mat,(n,n),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP,
                         borderMode=cv.BORDER_REPLICATE)

@lru_cache(18)
def track_for(action):
    path=A/f'face{action}.npy'
    if not path.is_file():return None
    raw=np.load(path,allow_pickle=False)
    if raw.shape!=(240,7,2) or not np.isfinite(raw).all():
        raise ValueError(f'面部轨迹损坏，动作编号 {action}')
    with (A/f'action{action}.bin').open('rb') as stream:
        boxes=[]
        for pos,_ in offsets(action):
            stream.seek(pos+12)
            boxes.append(struct.unpack('>3i',stream.read(12)))
    lip=np.fromfile(A/f'lip{action}.dat','>f4').reshape(240,42).astype('f')
    manifest=A/'faces.json'
    records=json.loads(manifest.read_text('utf8')) if manifest.exists() else {}
    bias=seam_bias(records.get(str(action),{}).get('seam',[]))
    track=FaceTrack(raw,np.asarray(boxes,'f'),lip,7<=action<=10,bias,NEUTRAL.get(action))
    mesh=A/f'mesh{action}.npy'
    if mesh.is_file():
        track.attach_mesh(np.load(mesh,allow_pickle=False))
    return track

class FaceTrack:
    def __init__(self,raw,boxes,lip,closed,seam=0.,neutral=None):
        original=boxes[:,1:]
        span=boxes[:,0]
        unit=float(np.median(span))*.007
        pts=np.stack([stabilize(raw[:,i],unit) for i in range(7)],axis=1)
        eye=pts[:,1]-pts[:,0]
        eye_angle=np.arctan2(eye[:,1],eye[:,0])
        lip_angle=np.arctan2(lip[:,21]-lip[:,1],lip[:,20]-lip[:,0])
        # Preserve natural asymmetry. Eye slope drives the change; the smile
        # sets a per-take neutral offset, not a per-phoneme rotation.
        bias=np.clip(np.median(lip_angle-eye_angle),-.042,.042)
        roll=stabilize(eye_angle,.008)+bias
        roll+=.18*np.clip(lip_angle-roll,-.036,.036)
        roll=np.clip(roll+seam,-.32,.32)
        c,s=np.cos(roll),np.sin(roll)
        axis=np.stack((c,s),1)
        vertical=np.stack((-s,c),1)
        # Eye distance changes with scale. Fall back to the recorded face
        # width on a steep turn so perspective is not applied twice.
        size=stabilize(1.54*np.linalg.norm(eye,axis=1),unit)
        prior=stabilize(span,unit)
        size+=smooth((np.abs(lip[:,40])-.19)/.25)*(prior-size)
        size=np.clip(size,.965*prior,1.035*prior)
        nose,mouth,chin=pts[:,2],pts[:,3],pts[:,4]
        offset=mouth-nose
        local=np.stack(((offset*axis).sum(1),(offset*vertical).sum(1)),1)/size[:,None]
        # Remove jitter in head-local coordinates. A talking legacy source
        # must not impose its own changing mouth opening on the new audio.
        stable=stabilize(local,.0035)
        measured=np.zeros((len(size),3),'f')
        if not closed:
            # Estimate a *closed* anchor from this take's calibration frame.
            # A slow change of pitch can move this anchor. The recorded vowel
            # cannot. Never low-pass absolute head translation or rotation here.
            if neutral is None:neutral=int(np.argmin(local[:,1]))
            pitch=((nose-pts[:,:2].mean(1))*vertical).sum(1)/size
            pitch=cv.GaussianBlur(pitch[:,None],(1,35),0,sigmaY=6,
                                  borderType=cv.BORDER_REPLICATE).ravel()
            delta=np.clip(pitch-pitch[neutral],-.025,.025)
            profile=smooth((abs(lip[:,40])-.21)/.39)
            stable[:,1]=np.clip(local[neutral,1],.119,.138)-.21*delta+.008*profile
            # Corner resizing from puckering must not pull the centre across
            # the face. Keep the real lateral shift on turns.
            stable[:,0]=.64*stable[:,0]+.36*(np.median(local[:,0])-
                             .30*((nose-pts[:,:2].mean(1))*axis).sum(1)/size)
        bound=nose+size[:,None]*(stable[:,:1]*axis+stable[:,1:]*vertical)
        centre=mouth+.32*(bound-mouth) if closed else bound
        error=np.linalg.norm(mouth-original,axis=1)/span
        trust=1.-smooth((error-.019)/.031)
        centre=original+trust[:,None]*(centre-original)
        jaw=np.clip(((chin-centre)*vertical).sum(1)/size,.215,.39)
        if not closed:
            # Measure the old jaw on the *actual* source frames. Filtering
            # the mouth itself too heavily leaves old vowels behind after
            # inverse warping. Only the neutral length varies slowly.
            length=((.78*raw[:,4]+.22*chin-nose)*vertical).sum(1)/size
            base=np.clip(length[neutral],.395,.433)-.46*delta+.024*profile
            measured[:,0]=np.clip(length-base,-.046,.139)
            measured[:,1]=np.clip((((.78*raw[:,3]+.22*mouth)-centre)*vertical).sum(1)/size,-.035,.095)
            width=((pts[:,6]-pts[:,5])*axis).sum(1)/size
            measured[:,2]=np.clip(width-width[neutral],-.122,.075)*(1-profile)
            jaw=base-stable[:,1]
        # Project the actual corner positions onto the head's transverse
        # axis. Normalising to this actor's frontal width avoids replaying
        # a rounded vowel from a speaking source as extra perspective.
        corners=pts[:,5:7]-centre[:,None,:]
        halves=np.abs((corners*axis[:,None,:]).sum(2))/size[:,None]
        near=np.argsort(abs(lip[:,40]))[:60]
        halves*=.192/np.clip(np.median(halves[near],axis=0),.12,.25)
        halves=stabilize(halves,.004)
        if not closed:
            asym=np.clip((halves[:,0]-halves[:,1])*.5,-.078,.078)
            halves=np.stack((.192+asym,.192-asym),1)
        # Interpolate absolute source landmarks rather than changing the
        # old matte when the new origin differs by less than one pixel.
        ring=original[:,None,:]+lip[:,:40].reshape(-1,20,2)*span[:,None,None]
        self.frames=np.column_stack((size,centre,ring.reshape(240,40),lip[:,40],
                        original[:,1]+span*lip[:,41],roll,halves,jaw,trust,measured)).astype('f')

    def attach_mesh(self,points):
        """Keep measured pose and depth, filtering only local residual jitter."""
        if points.shape!=(240,32,3) or not np.isfinite(points).all():
            raise ValueError('无效的面部网格轨迹')
        size=self.frames[:,0]
        angle=self.frames[:,3+ROLL]
        c,s=np.cos(angle)[:,None],np.sin(angle)[:,None]
        xy=(points[:,:,:2]-self.frames[:,None,1:3])/size[:,None,None]
        x,y=xy[:,:,0],xy[:,:,1]
        z=(points[:,:,2]-points[:,20:21,2])/size[:,None]
        grid=np.stack([x*c+y*s,y*c-x*s,z],axis=2)
        self.mesh=np.stack([stabilize(col,.004) for col in grid.transpose(1,0,2)],axis=1)
        self.frames=np.column_stack([self.frames,self.mesh.reshape(len(grid),-1)]).astype('f')

    def sample(self,k,z,box):
        row=self.frames[k]+(self.frames[k+1]-self.frames[k])*z
        g=box.astype('d',copy=True)
        g[2:]=row[:3]
        w,x,y=row[:3]
        p=row[3:].copy()
        ring=p[:40].reshape(-1,2)
        ring[:]=(ring-row[1:3])/w
        p[41]=(p[41]-y)/w
        return g,p
