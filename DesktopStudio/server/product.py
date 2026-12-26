"""Depth cues from a single product view. All scene coordinates are in 720p."""
import re

import cv2 as cv
import numpy as np

from contact import front
from engine import smooth


def light(item):
    """Match a soft upper-left window and the warm bounce near the floor.

    Filter premultiplied colours so a black or white transparent border does
    not turn into a fringe. Do not relight independent printing or add marks.
    """
    h,w=item.shape[:2]
    if max(h,w)>1280:
        k=1280/max(h,w)
        item=cv.resize(item,(max(2,round(k*w)),max(2,round(k*h))),interpolation=cv.INTER_AREA)
        h,w=item.shape[:2]
    f=item.astype('f')
    y=np.linspace(0,1,h,dtype='f')[:,None]
    x=np.linspace(0,1,w,dtype='f')[None]
    exposure=1.019-.035*x-.021*y-.066*smooth((y-.9)/.105)
    bounce=smooth((y-.61)/.4)
    for c,shift in enumerate((-.9,1.5,3.2)):
        f[:,:,c]=np.clip(f[:,:,c]*exposure+shift*bounce,0,255)*f[:,:,3]/255
    return np.rint(f).astype('uint8')


def anchor(item,kind,phrase):
    """Find a high-information interior area near the spoken feature."""
    u,v=.5,.46
    if re.search('底|脚|下方|支架|底座|sole|feet|base',phrase,re.I):v=.8
    elif re.search('盖|上方|鞋带|面板|太阳能板|电池板|顶部|lid|panel|top',phrase,re.I):v=.22
    elif re.search('手柄|把手|壶把|handle',phrase,re.I):u=.81
    elif kind=='brush':
        u=.8 if item[:,-item.shape[1]//4:,3].mean()>item[:,:item.shape[1]//4,3].mean() else .2
    elif kind=='shoe':u=.54
    # Use a coarse saliency field, not an unstable per-frame tracker.
    small=cv.resize(item,(80,80),interpolation=cv.INTER_AREA)
    alpha=(small[:,:,3]>171).astype('uint8')
    interior=cv.erode(alpha,np.ones((5,5),'uint8'))
    gray=cv.cvtColor(small,cv.COLOR_BGRA2GRAY)
    d=cv.magnitude(cv.Sobel(gray,cv.CV_32F,1,0),cv.Sobel(gray,cv.CV_32F,0,1))
    score=cv.GaussianBlur(np.minimum(d,145)*interior,(0,0),4)
    y,x=np.indices((80,80),dtype='f')/79.
    weight=(score+6)*np.exp(-((x-u)**2+(y-v)**2)/.057)
    if interior.any():weight*=interior
    return (float((x*weight).sum()/weight.sum()),float((y*weight).sum()/weight.sum()))


def projection(item,shape,kind,turn):
    """Small off-axis correction, not a simulated 360-degree spin."""
    w,h=shape
    depth={'power':.061,'shoe':.044,'brush':.021,'floor':.021,
           'pot':.014,'kettle':.013,'solar':.019}.get(kind,.027)
    # The bottom stays pinned to the contact plane. Keep the reflected
    # vanishing point outside the crop to avoid bending printed text.
    lean=.012*turn
    yaw=.023*turn
    to=np.float32([[depth+lean,max(yaw,0)],[1-depth+lean,max(-yaw,0)],
                   [1,1-max(yaw,0)*.35],[0,1-max(-yaw,0)*.35]])*[w-1,h-1]
    k,l=item.shape[:2]
    if w<l*.73 and h<k*.73:
        item=cv.resize(item,(max(3,round(w*1.24)),max(3,round(h*1.24))),interpolation=cv.INTER_AREA)
        k,l=item.shape[:2]
    src=np.float32([[0,0],[l-1,0],[l-1,k-1],[0,k-1]])
    transform=cv.getPerspectiveTransform(src,to.astype('f'))
    out=cv.warpPerspective(item,transform,(w,h),flags=cv.INTER_LINEAR)
    x,y,d,e=cv.boundingRect((out[:,:,3]>58).astype('uint8'))
    if min(d,e)<1:return out
    return out[y:y+e,x:x+d].copy()


def paint(tile,stamp,front_mask=None):
    alpha=stamp[:,:,3]
    color=cv.cvtColor(stamp,cv.COLOR_BGRA2BGR)
    # Keep all operations on the sprite footprint, even at 1080p.
    if front_mask is None:
        below=255-alpha
        cv.multiply(tile,cv.merge([below]*3),dst=tile,scale=1./255)
        cv.add(tile,color,dst=tile)
    else:
        visible=1-front_mask
        near=cv.GaussianBlur(front_mask,(0,0),max(2.,tile.shape[1]*.012))
        # The colour is already premultiplied. Normalising the weights
        # again here would darken translucent edges.
        under=(1-alpha.astype('f')*visible/255)[:,:,None]
        tile[:]=np.minimum(255,tile*under+color*(visible*(1-.16*near))[:,:,None]+.5)


class Display:
    def __init__(self,item,kind,span,cap,floor,flat,mode):
        self.item=light(item)
        self.kind=kind
        self.span,self.cap=span,cap
        self.floor,self.flat=floor,flat
        self.mode=mode
        self.fixed={}
        self.close=None

    def stamp(self,q,turn):
        if (q,turn) not in self.fixed:
            h,w=self.item.shape[:2]
            s=min(self.span/w,self.cap/h)*q
            size=(max(4,round(w*s)),max(4,round(h*s)))
            stamp=projection(self.item,size,self.kind,turn)
            self.fixed[q,turn]=stamp
        return self.fixed[q,turn]

    def draw(self,b,cx,foot,shadow,hands=None):
        q=b.shape[1]/720
        turn=.45 if cx<312 else (-.45 if cx>410 else .12)
        stamp=self.stamp(q,turn)
        h,w=stamp.shape[:2]
        x=int(np.clip(round(cx*q)-w//2,round(9*q),b.shape[1]-round(9*q)-w))
        bottom=round(foot*q)
        y=bottom-h
        alpha=stamp[:,:,3].astype('f')/255
        # A different angle can retain the same array extent.
        if getattr(shadow,'angle',None)!=turn:
            shadow.shape=None
            shadow.angle=turn
        shadow(b,alpha,x,bottom)
        tile=b[y:bottom,x:x+w]
        occ=front(tile,hands,x,y,q,795) if hands else None
        paint(tile,stamp,occ)

    def detail(self,b,index,phase,phrase):
        """Bake the contact plane once. Reframe the entire plane and its shadow
        together so the object cannot skate across a static patch of wood."""
        from shadow import Shadow
        h,w=b.shape[:2];q=w/720
        if self.close is None or self.close[0]!=index:
            k,l=self.item.shape[:2]
            full_w,full_h=(528,712) if self.floor else ((572,410) if self.flat else (526,638))
            size=min(full_w/l,full_h/k)*q
            turn=(-.65 if index%2 else .65) if self.mode!='steady' else 0.
            sprite=projection(self.item,(max(4,round(l*size)),max(4,round(k*size))),self.kind,turn)
            ph,pw=sprite.shape[:2]
            x=(w-pw)//2
            y=round((999 if self.floor else (875 if self.flat else 923))*q)-ph
            Shadow(self.floor,self.flat)(b,sprite[:,:,3].astype('f')/255,x,y+ph)
            paint(b[y:y+ph,x:x+pw],sprite)
            u,v=anchor(sprite,self.kind,phrase)
            self.close=(index,b,x+pw*u,y+ph*v)
        _,base,fx,fy=self.close
        if self.mode=='steady':return base.copy()
        z=float(smooth(phase if index%2==0 else 1-phase))
        zoom=1+(.62 if self.mode=='macro' else .265)*z
        # The focus point follows the feature. The backing, cast shadow and
        # product share the same eased move, with no independent bobbing.
        dx=float(np.clip(-(zoom-1)*(fx*1.45-w*.225),w*(1-zoom),0))
        dy=float(np.clip(-(zoom-1)*(fy*1.35-h*.175),h*(1-zoom),0))
        mat=np.float32([[zoom,0,dx],[0,zoom,dy]])
        return cv.warpAffine(base,mat,(w,h),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)

