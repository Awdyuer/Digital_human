"""Locate a product hero and removable UI, in coordinates of the original upload."""
from dataclasses import dataclass
import math
import cv2 as cv
import numpy as np


@dataclass
class Obstruction:
    kind: str
    # Half-open coordinates in the hero crop.
    box: tuple
    disk: bool = False

    def draw(self, mask, value=255):
        l,t,r,b=self.box
        if self.disk:
            cv.circle(mask,((l+r)//2,(t+b)//2),max(2,(r-l)//2),value,-1)
        else:
            cv.rectangle(mask,(l,t),(r-1,b-1),value,-1)


def hero_rect(b):
    # Photos of narrow objects need not be square. Require page elements
    # below the hero or controls above it before discarding part of a tall photo.
    h,w=b.shape[:2]
    if h<1.44*w or w<160:
        return None
    z=384/w
    small=cv.resize(b[:min(h,round(2.55*w)),:,:3], (384,round(min(h,2.55*w)*z)),interpolation=cv.INTER_AREA)
    rgb=small.astype('f')
    contrast=rgb.max(2)-rgb.min(2)
    light=rgb.min(2)>237
    blank=light.mean(1)
    ink=(rgb.min(2)<145).mean(1)
    below=slice(410,None)
    # Page text has repeated light/dark runs on many horizontal lines.
    # A long object on white may have the same average ink ratio but
    # normally gives only two transitions, one on either side.
    transitions=np.count_nonzero(np.diff(rgb[below].min(2)<145,axis=1),axis=1)
    text_rows=np.count_nonzero((transitions>11)&(ink[below]>.018)&(ink[below]<.6))
    pattern=np.mean(blank[below]>.78)>.21 and text_rows>=18
    color_rows=np.count_nonzero((contrast[below]>135).mean(1)>.32)
    toolbar=any(icon.kind=='toolbar' and icon.box[0]<w*.07
                for icon in find_controls(b[:w],toolbar_only=True))
    if not pattern and not (color_rows>=6 and (text_rows>=12 or toolbar)):
        return None
    if toolbar:return 0,0,w,w
    # Prefer a level seam with a run of near-white rows under the artwork.
    lo,hi=round(.90*384),min(len(small)-12,round(1.39*384))
    diff=np.mean(abs(np.diff(rgb,axis=0)),axis=(1,2))
    starts=[]
    for i in range(lo,hi):
        if blank[i:i+9].mean()<.84:continue
        strength=diff[i-1]+max(0,blank[i:i+8].mean()-blank[i-10:i].mean())*28
        if strength<15:continue
        starts.append((strength-.09*abs(i-384),i))
    end=max(starts)[1] if starts else 384
    top=max(0,end-384)
    if top<26:
        top=0
    elif diff[max(0,top-20):top+21].max()<13:
        top=0
    return 0,round(top/z),w,min(h,round(end/z))


def runs(mask):
    return np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2)


def find_controls(page,toolbar_only=False):
    # Normalize only for UI detection. Perform all retouching at input resolution.
    h0,w0=page.shape[:2]
    s=w0/540.
    rgb=cv.resize(page[:,:,:3],(540,round(h0/s)),interpolation=cv.INTER_AREA)
    h,w=rgb.shape[:2]
    hsv=cv.cvtColor(rgb,cv.COLOR_BGR2HSV)
    gray=cv.cvtColor(rgb,cv.COLOR_BGR2GRAY)
    white=(rgb.min(2)>213)
    bright=white.astype('uint8')
    overlays=[]
    def add(kind,l,t,r,b,disk=False):
        coords=tuple(round(v*s) for v in (l,t,r,b))
        overlays.append(Obstruction(kind,coords,disk))

    # A play icon must have both a right-pointing, isolated white triangle
    # and a bright circular outline. A white logo alone is insufficient.
    for co in [] if toolbar_only else cv.findContours(bright,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,ww,hh=cv.boundingRect(co)
        if not (19<=ww<=70 and 24<=hh<=90 and .52<ww/hh<1.1):continue
        if not (.38*w<x+ww/2<.62*w and .18*h<y+hh/2<.8*h):continue
        if not .33<cv.contourArea(co)/(ww*hh)<.73:continue
        if bright[y+hh//2,x:x+ww].mean()<.75 or bright[y+2,x+ww//2]:continue
        angles=np.arange(96)*math.pi/48
        best=(0,0,0,0)
        dil=cv.dilate(bright,np.ones((3,3),'uint8'))
        for cx in range(x+round(.27*ww),x+round(.53*ww),2):
            cy=y+hh//2
            if bright[cy,max(0,x-6)]:continue
            radii=np.arange(int(hh*.94),int(hh*1.37))
            def hits(rr):
                xx=np.rint(cx+rr[:,None]*np.cos(angles)).astype(int).clip(0,w-1)
                yy=np.rint(cy+rr[:,None]*np.sin(angles)).astype(int).clip(0,h-1)
                return dil[yy,xx].mean(1)
            scores=hits(radii)-.60*hits(radii-6)
            j=int(np.argmax(scores))
            best=max(best,(float(scores[j]),cx,cy,radii[j]))
        if best[0]>.48:
            _,cx,cy,r=best
            add('play',cx-r-3,cy-r-3,cx+r+3,cy+r+3,True)
            break

    # Anchor toolbar detection on a left-arrow glyph. Other controls must
    # sit on the same line and carry white strokes on a muted circle.
    center=None
    for y in range(34,min(145,h-22)):
        for x,end in runs(white[y,:84]):
            width=end-x
            if not 22<=width<=44 or not 5<=x<=34:continue
            n=int(.37*width)
            offsets=np.arange(3,n)
            score=sum(np.maximum.reduce([bright[y+sign*offsets,x+offsets+k] for k in (-1,0,1)]).mean() for sign in (-1,1))
            if score>1.52 and not bright[y-7,x+width*2//3]:
                center=(round(x+width/2),y,round(.78*width))
                break
        if center:break
    if center:
        cx,cy,rad=center
        add('toolbar',cx-rad-2,cy-rad-2,cx+rad+2,cy+rad+2,True)
        for right in (cx, round(cx*2.73),round(cx*4.56)):
            u=w-right
            roi=gray[max(0,cy-rad):cy+rad,u-rad:u+rad]
            if roi.size and .035<(roi>213).mean()<.41 and (roi<205).mean()>.51:
                add('toolbar',u-rad-3,cy-rad-3,u+rad+3,cy+rad+3,True)

    if toolbar_only:return overlays

    # Edge-attached discount ribbon. Match its horizontal run and vertical
    # alignment, rather than masking a fixed percentage of a red product.
    vivid=(hsv[:,:,1]>146)&(hsv[:,:,2]>130)
    strip=cv.morphologyEx(vivid.astype('uint8'),cv.MORPH_CLOSE,np.ones((7,17),'uint8'))
    rows=(strip.mean(1)>.28)&((strip[:,:12].mean(1)>.4)|(strip[:,-12:].mean(1)>.4))
    for start,end in runs(rows):
        if start<.70*h or end<.9*h or end-start<15:continue
        bars=runs(strip[start:end].mean(0)>.15)
        if not len(bars): continue
        l,r=max(bars,key=lambda z:z[1]-z[0])
        area=rgb[start:end,l:r]
        if r-l<135 or (l>9 and r<w-9):continue
        if (area.min(2)>200).mean()<.018 or np.median(abs(rgb[start].astype('f')-rgb[max(0,start-4)]))<12 and (r-l)>.8*w:continue
        add('ribbon',max(l-4,0),start-3,min(r+5,w),h)
        break

    # Floating live cards often have an orange footer, white symbols and a
    # dark rectangular frame. Limit destructive edits to confirmed geometry.
    red=(rgb[:,:,2]>215)&(rgb[:,:,1]<127)&(rgb[:,:,0]<90)
    blobs=cv.morphologyEx(red.astype('uint8'),cv.MORPH_CLOSE,np.ones((4,12),'uint8'))
    for co in cv.findContours(blobs,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]:
        l,t,d,k=cv.boundingRect(co)
        if not (72<d<168 and 14<k<52 and (l<48 or l+d>w-55) and .34*h<t<.91*h):continue
        if white[t:t+k,l:l+d].mean()<.024:continue
        bottom=t+k
        right=w-18 if l>w-148 and l+d<w-45 else l+d
        top=max(0,bottom-round((right-l)*1.83))
        if max((gray[top:t,max(0,l-4)]<155).mean(),(gray[top:t,min(w-1,right+4)]<155).mean())<.51:continue
        add('live',l-8,top-10,right+8,bottom+9)
    return overlays

