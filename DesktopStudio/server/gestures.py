"""Motion metadata and short, registered eyelid sequences for A01–A04."""
from functools import lru_cache
import cv2 as cv
import numpy as np

from engine import A, smooth
from contact import tracks

NEW = (7,8,9,10)


@lru_cache(1)
def blink_source():
    with np.load(A/'blink12.npz') as data:
        return data['frames'], data['corners']


@lru_cache(4)
def eyes(a):
    return np.load(A/f'eyes{a}.npy')


def sample(data, pos):
    pos = float(np.clip(pos,0,len(data)-1))
    k = min(len(data)-2,int(pos))
    return data[k]*(1-(pos-k))+data[k+1]*(pos-k)


def blink_times(take, duration, offset, pauses):
    # There may already be blinks in the take. Also avoid strong head turns
    # and the first and last half second of each visible shot.
    if take.a not in NEW or duration<2.25:
        return []
    p = eyes(take.a)
    aperture = np.linalg.norm(p[:,[4,6]]-p[:,[5,7]],axis=2).mean(1)
    native = np.flatnonzero(aperture < np.median(aperture)*.82)/24-take.start
    chosen = []
    slots = np.arange(.65,duration-.5,.04)
    preferred = (duration*.50,) if duration<6.35 else (duration*.29,duration*.79)
    for i, target in enumerate(preferred):
        target += (.13,-.09,.07,-.12)[take.a-7]
        if np.any(abs(native-target)<2.35):
            continue
        valid = []
        for t in slots:
            if abs(t-target)>.84 or np.any(abs(native-t)<2.4) or (chosen and t-chosen[-1][0]<2.65):
                continue
            k = int((t+take.start)*24)
            if np.max(abs(take.lip[k-5:k+6,40]))>.135:
                continue
            # Prefer phrase boundaries and stable gaze, not a fixed beat.
            distance = np.min(abs(pauses-offset-t-.035),initial=5.)
            bonus = .72*np.exp(-.5*(distance/.105)**2)
            turn = np.ptp(take.lip[k-5:k+6,40])
            valid.append((abs(t-target)-bonus+turn*2,t))
        if valid:
            t = float(min(valid)[1])
            chosen.append((t,(i+take.a+round(offset))%2))
    return chosen


@lru_cache(2)
def blink_motion(variant):
    # Only 8 pairs per performance. Estimate both directions once, on the
    # tiny real eyelid crops, and reuse for every frame rate and shot.
    clip = blink_source()[0][variant]
    gray = [cv.cvtColor(b,cv.COLOR_BGR2GRAY) for b in clip]
    yy,xx = np.indices(gray[0].shape,dtype='f')
    def flow(a,b):
        return cv.calcOpticalFlowFarneback(a,b,None,.5,2,11,4,5,1.1,0)
    return np.dstack((xx,yy)), [(flow(a,b),flow(b,a)) for a,b in zip(gray,gray[1:])]


def lid_frame(variant, pos):
    frames = blink_source()[0][variant]
    k = int(pos)
    z = float(pos-k)  # keep float32 flow maps for numpy timestamps too
    if z<.001:
        return frames[k]
    grid, motion = blink_motion(variant)
    fwd,rev = motion[k]
    a = cv.remap(frames[k],grid-z*fwd,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    b = cv.remap(frames[k+1],grid-(1-z)*rev,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    w = float(smooth(z))
    return cv.addWeighted(a,1-w,b,w,0)


def speech_expression(pcm):
    """50 Hz envelope with a short anticipation before voiced accents."""
    if pcm is None or len(pcm)<640:
        return None
    rms = np.sqrt(np.mean(np.pad(pcm,(0, -len(pcm)%320)).reshape(-1,320)**2,axis=1))
    if rms.max()<.00045:
        return None
    level = np.clip(rms/max(.003,np.percentile(rms,90)),0,1)
    def blur(x,s):
        return cv.GaussianBlur(x[:,None],(1,6*s+1),s,borderType=cv.BORDER_REPLICATE).ravel()
    sustained = blur(level,9)
    accent = np.maximum(blur(level,4)-.85*blur(level,17),0)
    # Lift on a phrase onset, relax through a pause. No periodic oscillation.
    brow = np.clip(blur(accent,3)*3.4+.34*sustained,0,1)
    smile = np.clip(sustained*1.48,0,1)
    return np.column_stack((np.r_[brow[3:],brow[-1:].repeat(min(len(brow),3))],smile))


def expression(im, take, t, drive, absolute):
    if drive is None or take.a not in NEW:
        return
    pos = 24*(take.start+t)
    gain = smooth((.16-abs(sample(take.lip[:,40],pos)))/.11)
    brow,cheek = gain*sample(drive,absolute*50)
    if max(brow,cheek)<.02:
        return
    # Work in a head-local coordinate frame, leaving gaze, nose, lips,
    # jaw and the foreground matte alone.
    eyes4 = sample(eyes(take.a),pos)[:4]
    left,right = eyes4.reshape(2,2,2).mean(1)
    mid = (left+right)*.5
    d = np.linalg.norm(right-left)
    if d<15:
        return
    ux,uy = (right-left)/d
    x,y = np.maximum(0,np.floor(mid-[1.2*d,.85*d]).astype(int))
    right_edge,bottom = np.ceil(mid+[1.2*d,.72*d]).astype(int)
    patch = im[y:bottom,x:right_edge,:3]
    yy,xx = np.indices(patch.shape[:2],dtype='f')
    u = ((xx+x-mid[0])*ux+(yy+y-mid[1])*uy)/d
    v = ((yy+y-mid[1])*ux-(xx+x-mid[0])*uy)/d
    outer = abs(u)
    # Compact supports avoid moving the irises or the lip synthesis patch.
    arch = smooth(1-((outer-.5)/.51)**2-((v+.335)/.275)**2)
    lift = smooth(1-((outer-.64)/.46)**2-((v-.342)/.292)**2)
    delta = d*(.041*brow*arch*(1+.12*u)+.017*cheek*lift)
    map_x = (xx-uy*delta).astype('f')
    map_y = (yy+ux*delta).astype('f')
    patch[:] = cv.remap(patch,map_x,map_y,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)



def apply_blink(im, take, t):
    for center, variant in take.blinks:
        # A faster downstroke and a longer recovery, with the closed
        # phase of each recording centred on the chosen speech boundary.
        dt = t-center
        shut,release = ((.118,.193),(.105,.17))[variant]
        pos = 4+4*dt/(shut if dt<0 else release)
        if not 0<pos<8:
            continue
        corners = blink_source()[1]
        src = lid_frame(variant,pos)
        source = sample(corners[variant],pos)
        target = sample(eyes(take.a),(t+take.start)*24)[:4]
        fade = smooth(min(pos/2.4,(8-pos)/2.8))
        for i in (0,2):
            a,b = source[i:i+2]
            u,v = target[i:i+2]
            center_xy = (u+v)/2
            w = np.linalg.norm(v-u)
            # Fit the two eye corners separately to retain the host's gaze,
            # eyelid tilt, and asymmetry. The eyebrows stay in the live take.
            ratio = complex(*(v-u))/complex(*(b-a))
            m = np.array([[ratio.real,-ratio.imag],[ratio.imag,ratio.real]],'f')
            x,y = np.floor(center_xy-[w,.59*w]).astype(int)
            tile = im[y:y+int(1.18*w),x:x+int(2*w),:3]
            h,l = tile.shape[:2]
            mat = np.column_stack((m,u-m@a-[x,y]))
            patch = cv.warpAffine(src,mat,(l,h),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
            yy,xx = np.ogrid[:h,:l]
            r = ((xx+x-center_xy[0])/(.81*w))**2+((yy+y-center_xy[1])/(.415*w))**2
            skin = (r>.78)&(r<1.12)
            tint = np.clip((tile[skin].astype('f')-patch[skin]).mean(0),-22,22)
            alpha = (smooth((1.02-r)/.56)*fade)[:,:,None]
            tile[:] = np.clip(tile+(patch+tint-tile)*alpha+.5,0,255)


def plan_attention(take,shot,floor,enabled):
    """One brief glance motivated by the copy. Keep the rest camera-facing."""
    take.attention=None
    if not enabled or take.a not in NEW:return
    length=shot['end']-shot['start']
    if length<1.45 or shot['tag'] in ('购买引导','开场','推荐'):return
    center=float(np.clip(shot['cue']-shot['start']+.14,.70,length-.6))
    if take.a in (7,8):
        focus=(5 if take.a==7 else 5.45)-take.start
        center=float(np.clip(.5*focus+.5*center,.65,length-.58))
    side={7:-1.,8:1.,9:-.55 if floor else 0.,10:-.56 if floor else .06}[take.a]
    candidates=[center,center+.52,center-.52,.58*length]
    for c in candidates:
        if not .46<c<length-.4:continue
        pos=24*(take.start+c)
        if any(abs(c-b)<.52 for b,_ in take.blinks):continue
        if abs(sample(take.lip[:,40],pos))>.13:continue
        take.attention=(c,side,.92 if floor or take.a==9 else .71)
        return


def glance(im,take,t):
    if not getattr(take,'attention',None):return
    center,horizontal,vertical=take.attention
    # Fast saccade, short fixation, slower return. No oscillating gaze.
    dt=t-center
    if not -.31<dt<.39:return
    pos=24*(take.start+t)
    if any(abs(t-c)<.24 for c,_ in take.blinks):return
    gain=smooth((dt+.31)/.155)*smooth((.39-dt)/.22)
    gain*=smooth((.16-abs(sample(take.lip[:,40],pos)))/.075)
    if gain<.012:return
    points=sample(eyes(take.a),pos)
    for i in (0,2):
        a,b=points[i:i+2]
        upper,lower=points[i+4:i+6]
        width=np.linalg.norm(b-a)
        gap=np.linalg.norm(upper-lower)
        if width<13 or gap<.24*width:continue
        mx,my=(upper+lower)*.5
        xl,yt=max(0,round(mx-width*.62)),max(0,round(my-gap*.85))
        tile=im[yt:round(my+gap*.85),xl:round(mx+width*.62),:3]
        yy,xx=np.indices(tile.shape[:2],dtype='f')
        u,v=xx+xl-mx,yy+yt-my
        v=v-((b[1]-a[1])/width)*u
        # Keep endpoints, lids and catchlights attached to their original
        # regions. Eyes are about twenty pixels wide on the native takes.
        support=smooth((1-(u/(.475*width))**2-(v/(.53*gap))**2)/.63)
        move=float(gain*smooth((gap/width-.23)/.115))*support
        uv=(xx-horizontal*.061*width*move,yy-vertical*.098*gap*move)
        tile[:]=cv.remap(tile,uv[0].astype('f'),uv[1].astype('f'),cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)


# First / last fully supported frame in the 24 fps packed A01 and A02.
# Direction uses the same limits when trimming a themed showcase.
PALM_STEADY = {7:(70,179), 8:(87,178)}


def palm(take, t, scale, dx, dy):
    """Use the anatomical presenting hand. No product on the resting wrist."""
    pos = 24*(take.start+t)
    side = take.a-7
    p = sample(tracks()[take.a,:,side],pos)
    # Phase gates calibrated on the packed takes, not the original 15 s files.
    first, last = PALM_STEADY[take.a]
    opacity = smooth((pos-(first-9))/9)*smooth(((last+9)-pos)/9)
    if p[9,1]<310 or p[9,1]>525 or abs(p[12,0]-p[0,0])<60:
        opacity = 0.
    cx,foot = p[[5,9,13,17]].mean(axis=0)*scale+[dx,dy]
    return float(cx),float(foot-5*scale),float(opacity)

