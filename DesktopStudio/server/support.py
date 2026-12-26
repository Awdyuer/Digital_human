"""Subpixel product placement on the two open-palm shots. Coordinates in source pixels."""
from functools import lru_cache

import cv2 as cv
import numpy as np

from contact import tracks
from engine import smooth
from gestures import palm, sample


@lru_cache(2)
def support_track(action):
    # Smooth the plane more than the translation. Do not feed camera motion back
    # into the product scale or estimate roll from a single foreshortened joint.
    p = tracks()[action, :, action-7]
    tips = p[:, [8, 12, 16]].mean(1)
    heel = p[:, [0, 5, 9, 13, 17]].mean(1)
    v = tips-heel
    slope = np.divide(v[:, 1], v[:, 0], out=np.zeros(len(p),'f'), where=abs(v[:, 0])>35)
    slope = cv.GaussianBlur(slope[:, None], (1, 11), 2.1).ravel().clip(-.48, .48)
    center = .9*p[:, [5,9,13]].mean(1)+.1*p[:, 0]
    center[:, 1] -= 0 if action==7 else 5
    return np.column_stack((center, slope))


def hand_layers(tile, hand, unit, depth):
    """Skin receiving light and the near lip of the palm are distinct layers."""
    hull = np.zeros(tile.shape[:2], 'uint8')
    near = np.zeros_like(hull)
    p = np.rint(hand*16).astype('i')
    cv.fillConvexPoly(hull, cv.convexHull(p[[0,1,2,3,5,9,13,17]]), 255, cv.LINE_AA, 4)
    for start in (1,5,9,13,17):
        cv.polylines(hull,[p[start:start+4]],False,255,round(unit*11),cv.LINE_AA,4)
    hull = cv.dilate(hull,cv.getStructuringElement(cv.MORPH_ELLIPSE,(7,7)))
    # In both open-hand takes the thumb sits BEHIND the object. Only let
    # the viewer-facing ridge of the fingers cross the lower contour.
    for start in (9,13,17):
        cv.polylines(near,[p[start:start+4]],False,255,round(unit*11),cv.LINE_AA,4)
    _,cr,cb = cv.split(cv.cvtColor(tile,cv.COLOR_BGR2YCrCb))
    skin = smooth((cr.astype('f')-133)/10)*smooth((132-cb.astype('f'))/10)
    skin *= hull.astype('f')/255
    receiver = cv.GaussianBlur(skin,(0,0),unit*1.15)
    lip = skin*(near.astype('f')/255)*smooth((depth+4.1*unit)/(2.3*unit))
    return receiver, cv.GaussianBlur(lip,(0,0),.7*unit)


class PalmProp:
    def __init__(self, item, kind, span, cap, q):
        self.q = q
        self.long = kind=='brush'
        self.tilt = .86 if self.long else (.22 if kind=='phone' else .46)
        h,w = item.shape[:2]
        s = min(.8*span/w, .82*cap/h)
        # Premultiplied colour prevents dark edges when rotating the cutout.
        size = tuple(np.maximum(3,np.rint(np.array([w,h])*s*q*1.25).astype(int)))
        from product import light, projection
        data=projection(light(item),size,kind,0.)
        self.sprite = data.astype('f')
        self.sprite[:,:,3] /= 255
        h,w = self.sprite.shape[:2]
        # Locate load-bearing pixels near the centre. A brush head or a tiny
        # detached speck should not hold the whole product above the palm.
        opaque = self.sprite[:,:,3]>.5
        cols = np.flatnonzero(opaque.any(0))
        core = cols[abs(cols-w*.5)<w*(.22 if self.long else .34)]
        if len(core):
            base = h-1-np.argmax(opaque[::-1,core],0)
            y = np.percentile(base,80)
        else:
            y = h-1
        self.pivot = np.array([w*.5,y])
        self.corners = np.array([[0,0],[w,0],[w,h],[0,h]])-self.pivot

    def draw(self, b, take, t, scale, dx, dy):
        opacity = palm(take,t,scale,dx,dy)[2]
        if opacity <= 0:
            return
        q = self.q
        unit = q*scale
        pos = 24*(t+take.start)
        cx,cy,slope = sample(support_track(take.a),pos)
        point = (np.array([cx,cy])*scale+[dx,dy])*q
        angle = np.arctan(slope)*self.tilt
        cs,sn = np.cos(angle),np.sin(angle)
        m = np.array([[cs,-sn],[sn,cs]])*(scale/1.25)
        bounds = self.corners@m.T
        # Fit around the contact point, never slide off the palm at the frame edge.
        margin = np.minimum(point, np.array(b.shape[1::-1])-point)-5*q
        fit = min(1.,np.min(margin/np.max(abs(bounds),axis=0)))
        if fit<=0:
            return
        m *= fit
        bounds *= fit
        x,y = np.maximum(0,np.floor(point+bounds.min(0)-12*unit).astype(int))
        right,bottom = np.ceil(point+bounds.max(0)+18*unit).astype(int)
        tile = b[y:bottom,x:right]
        h,w = tile.shape[:2]
        center = point-[x,y]
        mat = np.column_stack((m,center-m@self.pivot))
        # Foreshorten the far rim a little when the palm rolls. Pivot at the
        # pressure point; even a tilted brush must not drift from the hand.
        p=float(np.clip(slope,-.4,.4))*.085/max(1,self.sprite.shape[1])
        k=np.array([p,0.,1-p*self.pivot[0]])
        transform=np.vstack((mat+center[:,None]*(k-[0,0,1]),k))
        stamp=cv.warpPerspective(self.sprite,transform,(w,h))
        color,alpha = stamp[:,:,:3],stamp[:,:,3]
        hand = sample(tracks()[take.a,:,take.a-7],pos)*unit+[dx*q-x,dy*q-y]
        yy,xx = np.ogrid[:h,:w]
        depth = ((yy-center[1])-(xx-center[0])*slope).astype('f')
        receiver,front = hand_layers(tile,hand,unit,depth)
        # Two scales of contact, both projected from the actual silhouette.
        # A hole or a concave bottom casts less shadow than a solid base.
        contact = alpha*smooth((depth+14*unit)/(10*unit))
        soft = cv.GaussianBlur(contact,(0,0),4.8*unit)
        tight = cv.GaussianBlur(contact,(0,0),1.8*unit)
        shadow = (.24*soft+.33*tight)*receiver*(1-.74*front)
        under = tile.astype('f')*(1-shadow[:,:,None])
        rim = cv.GaussianBlur(front,(0,0),2*unit)
        shade = .13*rim+.09*smooth((depth+6*unit)/(5*unit))
        visible = (1-front)[:,:,None]
        result = under*(1-alpha[:,:,None]*visible)+color*visible*(1-shade[:,:,None])
        tile[:] = np.clip(tile+(result-tile)*opacity+.5,0,255)

