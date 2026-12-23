from pathlib import Path
from functools import lru_cache
import numpy as np
import cv2 as cv

@lru_cache(1)
def tracks():
    return np.load(Path(__file__).with_name('hands03.npy')).astype('f')
def fingers(take,t,scale,dx,dy):
    pos=min(239,24*(t+take.start));k=min(238,int(pos));z=pos-k
    result=[]
    for u,v in zip(*tracks()[take.a,k:k+2]):
        if not u.any() or not v.any() or np.linalg.norm(u[9]-v[9])>80:continue
        result.append((u*(1-z)+v*z)*scale+[dx,dy])
    return result

def front(tile,points,x,y,q,limit):
    h,w=tile.shape[:2]
    mask=np.zeros((h,w),'uint8')
    for hand in points:
        p=np.rint(hand*q-[x,y]).astype('i')
        if p[:,0].min()>=w or p[:,0].max()<0 or p[:,1].min()>=h or p[:,1].max()<0:continue
        radius=max(2,round(np.linalg.norm(p[5]-p[17])*.14))
        cv.fillConvexPoly(mask,cv.convexHull(p[[0,1,2,5,9,13,17]]),255)
        for j in (1,5,9,13,17):
            cv.polylines(mask,[p[j:j+4]],False,255,2*radius,cv.LINE_AA)
    if not mask.any():return None
    # Keep only skin inside the tracked hand, respecting the desktop plane.
    skin=cv.inRange(cv.cvtColor(tile,cv.COLOR_BGR2YCrCb),(45,133,70),(255,185,131))
    mask=cv.bitwise_and(mask,skin)
    mask[max(0,round(limit*q)-y):]=0
    if not mask.any():return None
    return cv.GaussianBlur(mask,(0,0),1.15*q).astype('f')/255
def shade(b,alpha,x,foot):
    # Project the lowest opaque pixels. Separated chair legs cast separate contact marks.
    h,w=alpha.shape
    rows=min(h,max(5,w//8))
    strip=alpha[-rows:]
    depth=max(2,round(w*.018))
    start=foot-depth;end=min(len(b),foot+depth+1)
    core=cv.resize(strip[::-1],(w,end-start),interpolation=cv.INTER_AREA)
    core*=np.linspace(.32,0,len(core),dtype='f')[:,None]
    left=max(0,x-w//5);right=min(b.shape[1],x+w+w//5)
    r=max(8,round(w*.075));top=max(0,foot-r);bottom=min(len(b),foot+r+1)
    field=np.zeros((bottom-top,right-left),'f')
    field[start-top:end-top,x-left:x+w-left]=core
    field=cv.GaussianBlur(field,(0,0),max(1,w*.015),sigmaY=max(1,w*.005))
    u=np.arange(left,right,dtype='f')-x-w*.52
    v=np.arange(top,bottom,dtype='f')[:,None]-foot
    field+=.24*np.exp(-.5*((u/(w*.34))**2+(v/max(2,w*.023))**2))
    sl=b[top:bottom,left:right]
    cv.multiply(sl,cv.merge([1-field]*3),dst=sl,dtype=cv.CV_8U)


def contact_shadow(b,x,foot,w,support,opacity):
    # A soft occlusion shadow on exposed skin, never on the wall behind the palm.
    depth=max(6,int(b.shape[1]/70))
    sl=b[foot-depth:foot+depth,x:x+w]
    skin=cv.inRange(cv.cvtColor(sl,cv.COLOR_BGR2YCrCb),(45,133,70),(255,185,131))
    u=np.linspace(-1,1,w,dtype='f')
    v=np.linspace(-1,1,len(sl),dtype='f')[:,None]
    dark=.29*opacity*np.exp(-1.6*u*u-3*v*v)*(skin/255.)
    sl[:]=sl*(1-dark[:,:,None])
