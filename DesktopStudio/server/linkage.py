"""Drive the recorded lower face from the mouth that will actually be shown."""
from dataclasses import dataclass
from functools import lru_cache

import cv2 as cv
import numpy as np

from engine import net,smooth
from face_pose import CHIN, ROLL, TRUST, SOURCE_JAW, SOURCE_SEAM, SOURCE_WIDTH


@lru_cache(1)
def meter():
    return net('mouth_meter')


@lru_cache(1)
def enamel():
    return net('enamel')


def oral_detail(out,gap,rest,yaw):
    """Enhance visible enamel before reprojection, never the next tween key."""
    if out is None or len(out)!=256:return out
    gain=.75*float(smooth((gap-.013)/.024))*(1.-float(smooth(rest/.72)))
    gain*=1.-float(smooth((abs(yaw)-.16)/.28))
    if gain<.01:return out
    area=np.s_[52:124,64:192]
    patch=np.ascontiguousarray(out[area].transpose(2,0,1)[None],dtype='f')*(1./255.)
    # A small signed brightness correction learnt on the same speaker. No
    # extra teeth, RGB tint, pasted texture, alpha or motion carried over.
    delta=enamel().run(None,{'patch':patch})[0][0,0]
    result=out.copy()
    result[area]+=np.clip(delta*(255.*gain),-16.,16.)[:,:,None]
    return result


def readout(out):
    # Same canonical 192 x 112 of 256 region as the supervised training crop.
    n=len(out)
    tile=out[n//8:9*n//16,n//8:7*n//8]
    patch=cv.resize(tile,(96,56),interpolation=cv.INTER_AREA)
    patch=np.ascontiguousarray(patch.transpose(2,0,1)[None],dtype='f')*(1./255.)
    values=meter().run(None,{'patch':patch})[0][0]
    return tuple(float(x) for x in np.clip(values,[0.,.19,-.08],[.195,.47,.03]))


def opening_limit(action,span,yaw):
    # Limits correspond to the upper tail of measured vowel apertures in
    # these takes. Retain a little more headroom on the close shots.
    base=.119 if action<6 else (.123 if action<=10 else .128)
    base-=.011*(1.-float(smooth((span-105.)/145.)))
    return base*(1.-.19*float(smooth((abs(yaw)-.115)/.28)))


@dataclass(frozen=True)
class State:
    gap:float
    jaw:float
    shift:float
    corner:float
    squeeze:float
    pressure:float
    width:float


class Motion:
    """Causal state in head-local units. One instance per shot, never per job."""
    def __init__(self,action):
        self.action=action
        self.last=None
        self.limited=0

    def advance(self,t,shape,cue,rest,span,yaw,reduction=0.):
        gap,width,corner_y=map(float,shape)
        seal,rounding,wide,fricative,spread,hiss=map(float,cue)
        dt=0. if self.last is None else t-self.last
        self.last=t
        fresh=not .001<dt<.064
        step=min(2.,max(1.,50.*dt))
        turn=1.-.67*float(smooth((abs(yaw)-.13)/.31))
        active=(1.-rest)*turn
        limit=opening_limit(self.action,span,yaw)
        # Fade the extra pressure on an already closing /b/, /p/ or /m/.
        falling=0. if fresh else max(0.,self.raw-gap)/step
        pressure=.24*active*seal*float(smooth((gap-.014)/.048))*(1.-.89*float(smooth(falling/.022)))
        target=min(limit,gap*(1.-pressure))
        velocity=0. if fresh else (gap-self.raw)/step
        if not fresh:
            # Resist isolated leaps in either direction without holding an
            # actually closed mouth open. The same constants work at 25 Hz.
            d=target-self.aperture
            gain=1.-(.27 if d>=0 else .155)**step
            # Reject tiny reversals in a sustained vowel. Never add a
            # frame of latency to an onset, contact or rapid release.
            if velocity*self.velocity<0. and gap>.027 and rest<.06 and seal<.12:
                flutter=1.-float(smooth((max(abs(velocity),abs(self.velocity))-.009)/.011))
                gain+=flutter*(1.-.54**step-gain)
            # A sudden collapse can remove an entire row of teeth in
            # 20 ms. Bound just the penultimate step while a real opening
            # exists. Never paint a gap onto a closed or occluded frame.
            braking=float(smooth((falling-.030)/.018))*float(smooth((gap-.012)/.01))
            braking*=1.-max(seal,rest)
            target=self.aperture+float(np.clip(gain*d,(-.044+.005*braking)*step,.033*step))
            target=min(limit,target,gap+.006+.009*braking)
            if gap<.012:target=gap
        # At a /b/, /p/ or /m/ contact the decoder sometimes leaves a thin
        # black slit. Bridge only this last few pixels. Leave fully closed
        # lips and the next broad vowel alone, even on a timing mismatch.
        contact=active*seal*float(smooth((gap-.011)/.009))*float(smooth((.048-gap)/.022))
        contact*=1.-float(smooth((falling-.015)/.008))
        target+=contact*min(0.,gap-.010-target)
        if reduction>.0:
            target-=min(max(0.,target-.026),reduction)
        if gap>limit+.001 or gap-target>.012:self.limited+=1
        self.aperture=target
        self.raw=gap
        self.velocity=velocity if rest<.998 else 0.
        squeeze=np.clip(gap-target,-.015,.082)
        # The decoder is trained around the middle of the opening. The
        # upper lip moves far less than the lower one during a broad vowel.
        audible=1.-float(smooth((rest-.06)/.94))
        gap=target*audible
        vowel=max(0.,gap-.006*audible)
        purse=float(smooth((.355-width)/.068))
        drive=turn*(.57*vowel+.009*purse*audible+.003*wide*audible)
        shift=turn*(.385*vowel+.012*purse*audible)
        # Positive values lift and extend both corners. The actual width,
        # not the estimated phoneme alone, also controls the cheek folds.
        corner=float(np.clip(.54*spread-.64*rounding+.23*wide-.22*seal+
                            5.0*(width-.36)-4.5*(corner_y+.028),-.9,.85))*active
        if fresh:
            self.jaw=drive
            self.center=shift
            self.corner=corner
        else:
            self.jaw+=(1.-.49**step)*(drive-self.jaw)
            self.center+=(1.-.29**step)*(shift-self.center)
            self.corner+=(1.-.45**step)*(corner-self.corner)
        if rest>=.998:
            self.jaw=self.center=self.corner=self.aperture=0.
        return State(gap,self.jaw,self.center,self.corner,float(squeeze),pressure,width)


def articulate(img,x,y,span,p,state,muscle=None):
    """One inverse warp for the native jaw, cheek folds and chin/neck edge.

    Return the source lip ring in the new coordinate frame so the union matte
    still covers the old corners after a wide vowel. The actor alpha, eyes,
    shoulders and background outside the lower-face window are never remapped.
    """
    trust=float(p[TRUST])
    roll=float(p[ROLL])
    yaw=float(p[40])
    c,s=float(np.cos(roll)),float(np.sin(roll))
    recorded=float(p[SOURCE_JAW])
    old_seam=float(p[SOURCE_SEAM])
    chin=float(p[CHIN])+state.jaw
    profile=float(smooth((abs(yaw)-.275)/.31))
    # The chin landmark sits just inside the visible contour. Its excursion
    # understates the outline on wide vowels. Only compensate beyond a small
    # opening; keep a continuous falloff through both sides of the mandible.
    excess=max(0.,recorded-.039)
    drop=(state.jaw-recorded-.19*excess*(1.-profile))*trust*(1.-.28*profile)
    slide=(state.shift-old_seam)*trust
    corner=state.corner*trust
    widen=(.010*corner-.22*float(p[SOURCE_WIDTH]))*trust
    if max(abs(drop),abs(slide),abs(widen),abs(corner)*.01)<.00012:
        return p
    # Coordinates below describe the *desired* head. Evaluate the same
    # inverse displacement on the image and on the recorded lip contour.
    def field(u,v):
        side=np.clip(u/.13,-1.,1.)
        h=abs(u)
        j=v-state.shift
        rad=abs(u+.22*yaw)
        edge=chin-.79*rad*rad
        face=smooth((.47-rad)/(.40+.07*profile))
        jaw=smooth((v-state.shift-.014)/max(.135,chin-state.shift-.045))
        # Use neck pixels below the actual jaw as the transition margin.
        base=smooth((edge+.264-v)/.26)
        lips=smooth((j+.121)/.111)
        throat=face*base
        fold=smooth((h-.119)/.119)*smooth((.407-h)/.16)
        fold*=smooth(1-((j+.016)/.156)**2)
        fold*=np.clip(1.-1.75*yaw*side,.24,1.)
        dv=drop*jaw*throat+slide*(1.-jaw)*lips*smooth((.414-h)/.22)
        dv+=fold*(.10*drop-.010*corner)
        du=fold*side*(widen+.066*drop)-.34*yaw*dv
        if muscle is not None:
            reach,corners=muscle
            # Pull the near and far nasolabial folds by different amounts.
            # Move only low frequencies outside the inner lip seam. Do not
            # impart the decoder's horizontal correction to the jaw contour.
            k=(side+1.)*.5
            weight=reach[0]*(1.-k)+reach[1]*k
            stretch=np.clip(state.width-.357,-.065,.065)
            cheek=fold*weight
            pull_x=corners[0,0]*(1.-k)+corners[1,0]*k
            pull_y=corners[0,1]*(1.-k)+corners[1,1]*k
            du+=cheek*(side*.083*stretch+.19*np.clip(pull_x,-.017,.017))
            dv+=cheek*(.31*pull_y-.066*stretch+.036*drop)
            # Submental soft tissue responds to a rounded lower lip.
            pouch=smooth((v-state.shift-.063)/.076)*smooth((chin-v)/.14)
            pouch*=smooth((.222-rad)/.175)
            dv+=pouch*(.065*state.jaw-.032*stretch)
        return du,dv

    l=max(0,round(x-.62*span));r=min(img.shape[1],round(x+.62*span)+1)
    top=max(0,round(y-.30*span));end=min(img.shape[0],round(y+.66*span)+1)
    if min(end-top,r-l)<8:return p
    tile=img[top:end,l:r]
    # The displacement is smooth and low frequency. Interpolate the vector
    # field only; sample the full-resolution image once at subpixel offsets.
    rows,cols=tile.shape[:2]
    ny,nx=min(76,rows),min(92,cols)
    tx=((np.arange(nx,dtype='f')+.5)*(cols/nx)-.5+l-x)[None,:]/span
    ty=((np.arange(ny,dtype='f')+.5)*(rows/ny)-.5+top-y)[:,None]/span
    du,dv=field(c*tx+s*ty,c*ty-s*tx)
    vec=cv.resize(np.dstack((du*c-dv*s,du*s+dv*c)).astype('f'),(cols,rows))
    vec*=-span
    if tile.shape[2]==4:
        vec*=smooth((tile[:,:,3].astype('f')-185.)/70.)[:,:,None]
    vec[:,:,0]+=np.arange(cols,dtype='f')[None,:]
    vec[:,:,1]+=np.arange(rows,dtype='f')[:,None]
    tile[:,:,:3]=cv.remap(tile[:,:,:3],vec,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    q=p.copy()
    ring=q[:40].reshape(-1,2)
    u0=c*ring[:,0]+s*ring[:,1]
    v0=c*ring[:,1]-s*ring[:,0]
    u,v=u0,v0
    for _ in range(3):
        du,dv=field(u,v)
        u,v=u0+du,v0+dv
    ring[:,0]=c*u-s*v
    ring[:,1]=s*u+c*v
    return q
