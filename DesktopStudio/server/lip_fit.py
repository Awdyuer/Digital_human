"""CPU observation and inverse projection in the current face's tangent plane.

The acoustic decoder controls opening and timing. We observe its actual pixels
before fitting them to the projected neutral face. All distances here are in
units of face width. No absolute frame-space coordinates survive a scene cut.
"""
from functools import lru_cache

import cv2 as cv
import numpy as np

from engine import net,smooth
from face_pose import MESH,TRUST


@lru_cache(1)
def observer():
    return net('lip_points')


def observe(out):
    """Two 20-point loops, starting at the left outer and inner corners."""
    if out is None:return None
    # Equivalent to the 256px training crop followed by 2x2 averaging.
    n=len(out)
    if n==256:
        roi=out[24:152,16:240]
    else:
        roi=cv.resize(out,(256,256),interpolation=cv.INTER_LINEAR)[24:152,16:240]
    patch=cv.resize(roi,(112,64),interpolation=cv.INTER_AREA)
    if not np.isfinite(patch).all() or np.ptp(patch[13:49,22:90,1])<26:return None
    x=np.ascontiguousarray(patch.transpose(2,0,1)[None],dtype='f')*(1./255.)
    points=observer().run(None,{'patch':x})[0][0]
    if not np.isfinite(points).all():return None
    left,centre,right=points[[0,5,10],0]
    if (not -.32<left<-.04 or not .04<right<.32 or
        not -.113<centre<.113 or min(centre-left,right-centre)<.035 or
        not .025<points[15,1]-points[5,1]<.325):
        return None
    return points


def sharpen_mouth(image, mask, amount=0.16):
    """Restore restrained local edge detail in generated lips and enamel.

    The decoder output is intentionally smooth. Recover only high-frequency
    detail inside the supplied mouth mask and leave surrounding skin untouched.
    """
    if image is None or mask is None or not np.any(mask):
        return image
    amount=float(np.clip(amount, 0., .28))
    if amount <= 0.: return image
    src=np.asarray(image, dtype="f")
    blur=cv.GaussianBlur(src, (0,0), max(.65, .008*min(src.shape[:2])))
    residual=np.clip(src-blur, -12., 12.)
    m=np.clip(np.asarray(mask, dtype="f"), 0., 1.)[...,None]
    return np.clip(src + amount*residual*m, 0., 255.)

def measured_shape(shape,points,closing):
    """Prefer visible inner contours near a seal, reject damaged observations."""
    if points is None:return shape
    gaps=points[[36,35,34],1]-points[24:27,1]
    if (not np.isfinite(gaps).all() or np.min(gaps)<-.012 or
            np.max(gaps)>.182 or np.ptp(gaps)>.045):return shape
    gap=max(0.,float(.68*gaps[1]+.16*(gaps[0]+gaps[2])))
    gain=.82 if closing else .24
    return shape[0]+gain*(gap-shape[0]),shape[1],shape[2]


def upper_flow(prev,curr,ridge):
    """Bidirectional flow of a narrow upper-lip band in decoder coordinates."""
    n=len(prev)
    size=n*152/144
    x,y=(ridge*152+np.float32([72,49.2]))*n/144-.5
    samples=np.float32([(x+u*size,y+v*size) for u in (-.056,-.034,-.017,0.,.017,.034,.056)
                        for v in (-.009,.006)])
    opts=dict(winSize=(17,17),maxLevel=1,minEigThreshold=.000025,
              criteria=(cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,10,.01))
    nxt,forward,error=cv.calcOpticalFlowPyrLK(prev,curr,samples,None,**opts)
    back,reverse,_=cv.calcOpticalFlowPyrLK(curr,prev,nxt,None,**opts)
    ok=((forward[:,0]&reverse[:,0]).astype(bool)&(error[:,0]<18)
        &(np.linalg.norm(back-samples,axis=1)<.75))
    if ok.sum()<8:return None
    dx=(nxt[ok,0]-samples[ok,0])/size
    med=np.median(dx)
    if np.median(abs(dx-med))<.005 and abs(med)<.022:return float(med)
    return None


def texture_adjustment(flow,observed,delta,follow,carry,dt):
    """Filter only residual horizontal movement in a 50 Hz shot."""
    if not .001<dt<.026:return 0.
    # A new row of visible teeth may confuse either the landmark estimator
    # or the intensity tracker. Limit their disagreement and drift separately.
    predict=.55*observed
    shift=predict if flow is None else predict+np.clip(flow-predict,-.0027,.0027)
    err=shift+delta-follow
    return float(np.clip((carry-err)*.62**(dt*50),-.006,.006))


def surface(x,y,src,dst,lower=None):
    """Inverse mesh map. The upper and lower strips share two corners.

    Four projected landmarks form two bands meeting inside the mouth.
    A smooth blend across the bands keeps the enamel free of a hard seam.
    The outer guard vertices stay fixed. Sample the image only after all
    the acoustic displacements have been composed with this field.
    """
    delta=src-dst
    left,centre,right=dst[:,0]
    # Mapping the corners separately keeps a correction at the philtrum
    # from translating the whole mouth. Use strictly increasing knots.
    dl=np.clip((centre-x)/max(.04,centre-left),0.,1.)
    dr=np.clip((x-centre)/max(.04,right-centre),0.,1.)
    dl*=.65+.35*dl*(3.-2.*dl)
    dr*=.65+.35*dr*(3.-2.*dr)
    mid=1.-dl-dr
    # Asymmetric side views sometimes need to narrow the far half by over
    # one tenth of a face. A fixed outer margin would fold over itself.
    margin_l=max(.103,2.*abs(delta[0,0]))
    margin_r=max(.103,2.*abs(delta[2,0]))
    guard=smooth(np.minimum(1.+(x-left)/margin_l,1.+(right-x)/margin_r))
    dx=mid*delta[1,0]+dl*delta[0,0]+dr*delta[2,0]
    dy=mid*delta[1,1]+dl*delta[0,1]+dr*delta[2,1]
    if lower is not None:
        bottom,shift=lower
        blend=smooth((y-dst[1,1])/max(.074,bottom-dst[1,1]))
        dx+=mid*blend*(shift-delta[1,0])
    return x+guard*dx,y+guard*dy


def project(mesh,state,cue,observed,live):
    """Articulate a projected 3D mouth, preserving the existing head rotation.

    Depth is relative to the nose. Move vertices in a head-local 3D frame
    then project ONLY their displacement back along the measured eye axis
    (weak perspective). The base face is already foreshortened in the JPEG.
    """
    eye=mesh[31]-mesh[30]
    yaw=float(np.clip(np.arctan2(eye[2],eye[0]),-.82,.82))
    sn,cs=np.sin(yaw),np.cos(yaw)
    profile=float(smooth((abs(yaw)-.25)/.46))
    turn=float(smooth((abs(yaw)-.05)/.22))
    peaks=mesh[4:7].mean(0)
    apex=observed[4:7].mean(0)
    src=np.stack([observed[0],apex,observed[10]])
    # The philtrum interpolates between the subnasale and the upper ridge.
    # Its horizontal projection is more stable than the lip on the speaking
    # takes. Do not inherit their recorded smile width or open jaw.
    nose,phil=mesh[20],mesh[21]
    bridge=phil[0]+.78*(phil[0]-nose[0])
    centre=np.clip((.75 if live else .44)*peaks[0]+(.25 if live else .56)*bridge,-.042,.042)
    rounded=float(cue[1])
    pout=float(smooth((.355-state.width)/.066))
    protrude=.010*rounded+.009*pout
    # Opening lifts the ridge in front of the teeth. Recover the protrusion
    # along the local face normal; the two corners do not move with it.
    centre+=sn*(protrude+.021*min(1.,state.gap/.065)*(.35+.65*turn))
    corners=mesh[[0,10]]
    span=np.clip(corners[1,0]-corners[0,0],.16,.50)
    ratio=np.clip((peaks[0]-corners[0,0])/span,.245,.755)
    # Estimate how much of the visible half-width difference is explained
    # by depth, separately from an expression in a speaking source.
    depth=np.clip((corners[:,2].mean()-peaks[2]) / max(.54,cs),.065,.22)
    geometric=.5+np.clip(sn*depth/max(.27,span),-.255,.255)
    share=.72 if live else .46
    ratio=float(np.clip(share*ratio+(1.-share)*geometric,.24,.76))
    width=float(np.clip(src[2,0]-src[0,0],.20,.49))
    # The decoder already reflects rounding. Retain its articulation rather
    # than pulling a rounded vowel back to the width of the resting smile.
    neutral=span if live else .383*(1.-.18*profile)
    width=.88*width+.12*neutral
    width*=1.-.16*profile
    # Per-corner projection of a small tangential displacement. The far
    # corner is less mobile and disappears earlier on a larger turn.
    reach=np.clip(1.+np.array([1.,-1.])*sn*.86,.36,1.50)
    spread=.0065*state.corner*cs
    want=src.copy()
    want[:,0]=[centre-width*ratio-spread*reach[0],centre,
               centre+width*(1.-ratio)+spread*reach[1]]
    # Bind only the *skew* of the corners, never the original phoneme.
    baseline=float(np.clip(corners[1,1]-corners[0,1],-.032,.032))
    skew=(baseline-(src[2,1]-src[0,1]))*(.33 if live else .18)
    want[[0,2],1]+=np.array([-.5*skew,.5*skew])-.005*state.corner*reach
    # On the far side of a profile the apparent corner sits only a few
    # pixels from the philtrum. Follow that vertex instead of extrapolating
    # a fixed fraction of the frontal mouth onto the background.
    if profile>0:
        far=0 if yaw<0 else 2
        near=2-far
        sign=1. if far==0 else -1.
        apex=centre+sign*.017*profile
        want[1,0]=apex
        corner=corners[far//2,0]
        visible=max(.055,min(.16,(apex-corner)*sign))
        projected=apex-sign*visible
        want[far,0]+=profile*(projected-want[far,0])
        want[near,0]+=profile*.45*(corners[near//2,0]-want[near,0])
    # Keep natural movement at the peaks. Vertical opening stays acoustic.
    delta=want-src
    rate=.52+.48*turn
    delta[1,0]*=rate
    delta[[0,2],0]*=.49+.32*turn+.19*profile
    delta[:,0]=np.clip(delta[:,0],-.045-.115*profile,.045+.115*profile)
    delta[1,0]=np.clip(delta[1,0],-.046,.046)
    delta[:,1]=np.clip(delta[:,1],-.010,.010)
    # The lower lip follows the measured chin and protrudes less than the
    # upper ridge. Bounding its difference avoids shearing the teeth.
    aim=.6*centre+.4*np.clip(mesh[15,0],-.065,.065)-sn*.20*state.jaw
    low=np.clip((aim-observed[15,0])*(.52+.34*turn),delta[1,0]-.012,delta[1,0]+.012)
    if live:
        # A lifting upper lip comes closer to the philtrum in depth.
        # Its projected centre changes while the corners stay on the
        # cheeks. Use that measured direction, not a fixed pixel offset.
        near=smooth((abs(yaw)-.055)/.162)*(1.-smooth((abs(yaw)-.26)/.18))
        lifting=smooth((state.gap-.012)/.044)
        # If most of the available range was needed to correct a large
        # decoder bias, keep the primary anchor instead of overshooting it.
        room=smooth((.037-abs(delta[1,0]))/.013)
        lift=room*near*lifting*np.clip(.69*(phil[0]-peaks[0]),-.011,.011)
        delta[1,0]=np.clip(delta[1,0]+lift,-.046,.046)
        low=np.clip(low+.52*lift,delta[1,0]-.012,delta[1,0]+.012)
    return src,delta,float(low),reach


class Fit:
    def __init__(self):
        self.last=None
        self.active=False
        self.filtered=None
        self.muscle=None
        self.points=None
        self.stabilized=False
        self.previous_texture=None
        self.correction=0.

    def update(self,t,p,observed,state,cue,live,rest,texture=None):
        self.active=self.stabilized=False
        self.points=self.muscle=None
        prev,self.previous_texture=self.previous_texture,None
        self.correction=0.
        if (observed is None or len(p)<MESH+96 or p[TRUST]<.45 or rest>=.998):
            self.last=self.filtered=None
            return
        mesh=p[MESH:MESH+96].reshape(32,3)
        if not np.isfinite(mesh).all():return
        src,delta,low,reach=project(mesh,state,cue,observed,live)
        raw=np.r_[delta.ravel(),low].astype('f')*float(p[TRUST])
        # Filter position relative to the current upper ridge. A smoothed
        # correction alone follows, rather than cancels, decoder chatter.
        ridge=float(.68*mesh[4:7,0].mean()+.32*mesh[21,0])
        offset=float(src[1,0]+raw[2]-ridge)
        dt=t-self.last if self.last is not None else 0.
        if .001<dt<.064 and self.filtered is not None:
            # Stabilise only the bounded *residual*. Filtering face positions
            # would hold the mouth still on a turn. Filtering openings would
            # lose short closures and delay /p/ and /b/.
            diff=raw-self.filtered
            fast=float(smooth((np.max(abs(diff))-.004)/.018))
            gain=1.-(.62-.43*fast)**(dt*50.)
            raw=self.filtered+gain*diff
            ridge_gain=1.-(.58-.44*fast)**(dt*50.)
            anchored=ridge+self.offset+ridge_gain*(offset-self.offset)
            # Predicting fractional locations in a low-res lip crop has a
            # small noise floor. Correct only part of a subpixel fluctuation.
            amount=.48+.45*float(smooth((abs(anchored-src[1,0]-raw[2])-.002)/.004))
            change=amount*np.clip(anchored-src[1,0]-raw[2],-.015,.015)
            raw[2]=np.clip(raw[2]+change,-.046,.046)
            raw[-1]=np.clip(raw[-1]+change*.65,raw[2]-.012,raw[2]+.012)
            self.stabilized=True
        self.offset=offset if not self.stabilized else anchored-ridge
        self.last=t
        self.filtered=raw
        self.src=src
        self.dst=src+raw[:6].reshape(3,2)
        # The raw fit is valid, but the filtered correction can lag a
        # rapidly receding corner by a pixel. Clamp this residual instead
        # of flashing back to a different projection for just one frame.
        spans=np.diff(self.dst[:,0])
        if np.min(spans)<.035:
            self.last=self.filtered=None
            return
        for i,side in ((0,-1.),(2,1.)):
            if spans[i//2]<.052:
                self.dst[i,0]=self.dst[1,0]+side*.052
                self.filtered[2*i]=self.dst[i,0]-self.src[i,0]
        self.lower=float(observed[15,1]),-float(raw[-1])
        if texture is not None and len(texture)>=192:
            # Keep one head-aligned grayscale crop. Never average faces or
            # change the vertical control points that carry speech timing.
            gray=cv.convertScaleAbs(cv.cvtColor(texture,cv.COLOR_BGR2GRAY))
            if self.stabilized and prev is not None and .001<dt<.026:
                image,peak,delta0,ref,carry=prev
                if image.shape==gray.shape:
                    flow=upper_flow(image,gray,peak)
                    change=texture_adjustment(flow,src[1,0]-peak[0],raw[2]-delta0,
                                              ridge-ref,carry,dt)
                    change*=float(p[TRUST])*(1.-float(smooth((abs(p[40])-.31)/.20)))
                    # The independent corner guards and the original
                    # adjustment budget still apply after texture correction.
                    lo=max(-.046-raw[2],.052-(self.dst[1,0]-self.dst[0,0]))
                    hi=min(.046-raw[2],self.dst[2,0]-self.dst[1,0]-.052)
                    self.correction=float(np.clip(change,min(0.,lo),max(0.,hi)))
                    self.dst[1,0]+=self.correction
                    self.lower=self.lower[0],float(np.clip(self.lower[1]-.58*self.correction,
                          -raw[2]-self.correction-.012,-raw[2]-self.correction+.012))
            self.previous_texture=gray,src[1].copy(),float(raw[2]),ridge,self.correction
        self.points=observed
        self.nose_y=float(mesh[20,1])
        self.active=True
        self.muscle=(reach.astype('f'),self.dst[[0,2]]-self.src[[0,2]])

    def map(self,x,y):
        return surface(x,y,self.src,self.dst,self.lower)


def cover_shadow(native,driven,span):
    """Include the displaced source shadow only below a receding lower lip."""
    h=len(native)
    bottom=h-1-native[::-1].argmax(0)
    target=h-1-driven[::-1].argmax(0)
    exposed=(native.any(0)&driven.any(0))*smooth(((bottom-target)/span-.008)/.041)
    softened=cv.GaussianBlur(exposed.astype('f')[None,:],(0,1),max(1.,span*.027))[0]
    yy=np.arange(h)[:,None]
    return native|((yy>bottom)&(yy<=bottom+.048*span*softened)&native.any(0))


def seal_uv(u,v,points,amount):
    """Shrink the actual inner lip opening column by column before blending.

    u and v use the same 144-grid units as the single final image sample.
    The centre line may be curved or off axis even after roll correction.
    """
    if amount<=.001:return v
    top=points[20:31]
    lower=points[[20,39,38,37,36,35,34,33,32,31,30]]
    xs=.5*(top[:,0]+lower[:,0])
    if np.any(np.diff(xs)<.0005):return v
    x=(u-71.5)/152.
    y=(v-48.7)/152.
    centre=np.interp(x,xs,.5*(top[:,1]+lower[:,1])).astype('f')
    half=np.interp(x,xs,np.clip(.5*(lower[:,1]-top[:,1]),0.,.076),left=0.,right=0.).astype('f')
    dy=y-centre
    contact=np.tanh(dy/np.maximum(.003,half*(.32-.268*amount)))
    guard=smooth((.196-abs(dy))/.125)
    return v+(152.*amount)*half*contact*guard


def skin_mix(roi,pred,driven,native,alpha,span,far=None):
    """Keep pores and illumination on the source skin, not inside either lip."""
    combined=driven|native
    # A detector can undershoot a smile by a few pixels. A continuous,
    # signed-distance falloff avoids tracing the old outline in high pass.
    distance=cv.distanceTransform((~combined).astype('uint8'),cv.DIST_L2,3)
    skin=smooth((distance-.015*span)/max(2.,.023*span))[:,:,None]
    # A cheek-only exposure estimate misses the shadow below the lower
    # lip on a turning chin. Interpolate local colour residuals exclusively
    # from an exterior skin band. Pool first for bounded CPU cost at 1080p.
    diff=roi-pred
    valid=smooth((distance-.022*span)/max(1.,.021*span))
    valid*=smooth((.138*span-distance)/max(1.,.042*span))
    # Reject background/teeth and very dark occlusions, including a
    # high-contrast edge that falls just outside the old landmark loop.
    valid*=smooth((43.-np.max(np.abs(diff),axis=2))/12.)
    sample=np.dstack((diff*valid[:,:,None],valid)).astype('f',copy=False)
    small=cv.resize(sample,(43,33),interpolation=cv.INTER_AREA)
    pool=cv.GaussianBlur(small,(15,15),2.6,borderType=cv.BORDER_REPLICATE)
    field=pool[:,:,:3]/np.maximum(.092,pool[:,:,3:])
    local=cv.resize(np.clip(field,-32,32),(roi.shape[1],roi.shape[0]))
    lip_distance=cv.distanceTransform((~driven).astype('uint8'),cv.DIST_L2,3)
    outside=smooth((lip_distance-.006*span)/max(1.5,.027*span))
    pred=pred+local*(.89*outside)[:,:,None]
    if far is not None:
        # At large yaw the inverse map stretches the decoder cheek into
        # the space left behind by the recorded smile. Fill this narrow
        # wedge from real lit skin beside it, with no old lip/backdrop.
        g=roi[:,:,1].astype('f')
        red=roi[:,:,2]-g
        weight=smooth((distance-.011*span)/max(1.,.013*span))
        weight*=smooth((g-72.)/33.)*smooth((red-16.)/12.)*smooth((54.-red)/13.)
        tile=cv.resize(np.dstack((roi*weight[:,:,None],weight)),(43,33),interpolation=cv.INTER_AREA)
        kernel=cv.GaussianBlur(tile,(21,21),3.45,borderType=cv.BORDER_REPLICATE)
        lighting=kernel[:,:,:3]/np.maximum(kernel[:,:,3:],.0001)
        light=cv.resize(lighting,(roi.shape[1],roi.shape[0]))
        confidence=cv.resize(smooth(kernel[:,:,3]/.078),(roi.shape[1],roi.shape[0]))
        far_skin=smooth((lip_distance-.002*span)/max(1.,.016*span))
        actual=smooth((distance-.007*span)/max(1.,.016*span))
        fill=light+(roi-light)*actual[:,:,None]
        pred+=((fill-pred)*(.96*far*far_skin*confidence)[:,:,None])
    texture=cv.subtract(roi,cv.GaussianBlur(roi,(0,0),max(.8,.008*span)),dtype=cv.CV_32F)
    # Preserve high frequency detail on the transition, taper once, not twice.
    value=pred+skin*(.65*np.clip(texture,-10.,10.)+.45*(roi-pred))
    # Old lip/teeth pixels cannot participate in the soft outer skin ramp.
    # Preserve fully excluded pixels above the nostril guard.
    coverage=np.where(combined & (alpha>.01),1.,alpha)
    return np.clip(roi+(value-roi)*coverage[:,:,None]+.5,0,255).astype('uint8')
