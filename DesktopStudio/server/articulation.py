"""Time-aligned acoustic keyframes and local mouth detail on the CPU."""
from functools import lru_cache

import cv2 as cv
import numpy as np

from engine import smooth


def acoustic_curve(features):
    """Condition the 50 Hz feature clock with a symmetric, unit-gain FIR.

    The decoder groups adjacent 20 ms vectors into pairs. Overlapping
    windows switch pair parity once per frame. Suppress that oscillation
    before inference. Keep the actual waveform, cue times and poses intact.
    """
    x=np.asarray(features,dtype='f')
    if len(x)<2:return x.copy()
    y=np.pad(x,((2,2),(0,0)),mode='edge')
    return .39*x+.245*(y[1:-3]+y[3:-1])+.06*(y[:-4]+y[4:])


def protection(power,cues,rest):
    """Look either side of a 50 Hz endpoint, including untranscribed audio."""
    power=np.asarray(power,'f')
    level=np.sqrt(np.maximum(0,power)/max(.01,float(np.percentile(power,90))))
    level=cv.GaussianBlur(level[:,None],(1,5),0,sigmaY=1.05,
                          borderType=cv.BORDER_REPLICATE).ravel()
    padded=np.pad(level,(2,2),mode='edge')
    jump=np.abs(padded[4:]-padded[:-4])
    critical=(cues[:,0]>.13)|(rest>.015)|(jump>.46)
    # A vowel immediately following a sibilant or rounded vowel can open
    # quickly even at constant RMS. Guard the crossover, not the whole word.
    form=cues[:,2]-.65*cues[:,1]-.72*cues[:,5]
    padded=np.pad(form,(2,2),mode='edge')
    critical|=abs(padded[4:]-padded[:-4])>.73
    # 40 ms on each side, on the sound clock (including half-frame events).
    return cv.dilate(critical.astype('uint8')[:,None],np.ones((11,1),'uint8'))[::2,0].astype(bool)


@lru_cache(2)
def grid(n):
    y,x=np.indices((n,n),dtype='f')
    return np.dstack((x,y))


def halfway(before,after):
    # Align the *synthesized* mouth in both directions before temporal
    # interpolation. Never cross-fade the original open mouth into the patch.
    n=len(before)
    def luma(b):
        return cv.resize(cv.cvtColor(b,cv.COLOR_BGR2GRAY),(108,108)).clip(0,255).astype('uint8')
    x,y=luma(before),luma(after)
    if abs(x[24:58,33:75].astype('f')-y[24:58,33:75]).mean()>19:
        return None
    def remap(im,a,b):
        flow=cv.calcOpticalFlowFarneback(a,b,None,.5,2,11,3,5,1.1,0)
        coords=grid(n)-cv.resize(flow,(n,n))*(.5*n/108)
        return cv.remap(im,coords,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    a=remap(before,x,y)
    b=remap(after,y,x)
    return cv.addWeighted(a,.5,b,.5,0)


class SpeechFrames:
    def __init__(self,take):
        self.adaptive=getattr(take,'fps',25)==50 and getattr(take,'adaptive',True)
        self.last=self.ahead=None
        self.steps=self.tweens=self.protected=0
        self.direct_until=-1

    def predict(self,mouth,current,pose,t,rest):
        i=round(t*50)
        roll=float(pose[42]) if len(pose)>42 else 0.
        def run(at):
            self.steps+=1
            return mouth.infer(current,at)
        def key(value):
            self.last=(i,float(pose[40]),value,roll)
            return value
        # The input features are sampled at 50 Hz. For stable poses infer
        # both acoustic endpoints and warp the middle frame to its own time.
        # Renew the anchor immediately on onset, pose jump, rest or scene cut.
        seal=getattr(self,'cue',(0.,))[0]
        guard=getattr(mouth,'guard',None)
        direct=i<=self.direct_until or (guard is not None and (i>=len(guard) or guard[i]))
        if direct:self.protected+=1
        stable=(self.adaptive and not direct and seal<.12 and abs(i-50*t)<.001 and abs(pose[40])<.246 and
                rest<.08 and self.last is not None and abs(self.last[1]-pose[40])<.012
                and abs(self.last[3]-roll)<.018 and (len(pose)<47 or pose[46]>.8))
        if self.ahead is not None:
            n,pred=self.ahead
            self.ahead=None
            if stable and n==i:return key(pred)
        # Never predict a spare endpoint on the first frame of a product cut.
        if (stable and self.last[0]==i-1 and i+1<getattr(self,'end_frame',np.inf)
            and i*2+4<len(mouth.rest) and
            (guard is None or not guard[i+1]) and
            np.max(mouth.rest[max(0,i*2-2):i*2+4])<.08):
            future=run((i+1)/50)
            self.ahead=i+1,future
            mid=halfway(self.last[2],future)
            if mid is not None:
                self.tweens+=1
                return mid
            self.ahead=None
            self.direct_until=i+2
        return key(run(t))


def detail(pred,oval,turn,rest):
    """Enhance existing lip ridges. Preserve enamel texture and natural colour."""
    if rest>=.91:return
    zone=oval<1.28
    x,y,w,h=cv.boundingRect(zone.astype('uint8'))
    if w<10 or h<6:return
    tile=pred[y:y+h,x:x+w]
    gray=cv.cvtColor(tile,cv.COLOR_BGR2GRAY)
    # Only apply highlight rolloff on low-chroma enamel inside the mouth.
    # No whitening template or donor teeth are inserted.
    chroma=tile.max(2)-tile.min(2)
    inside=smooth((1.16-oval[y:y+h,x:x+w])/.44)
    tooth=smooth((gray-118)/43)*smooth((53-chroma)/31)*inside
    contrast=gray-cv.GaussianBlur(gray,(0,0),max(.7,.010*w))
    high=np.minimum(6,np.maximum(0,gray-213)*.22)
    target=(.31*inside+.10*tooth)*np.clip(contrast,-9,10)-high*tooth
    tile+=((1-rest)*(1-.58*turn)*target)[:,:,None]
