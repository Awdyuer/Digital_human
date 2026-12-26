"""Shoe mattes and projected shadows for fixed-camera full-length studio shots.

All geometry is relative to the 720 x 1280 working plane. A take's real foot
placement anchors the camera; changes in its face position must not move it.
"""
import cv2 as cv
import numpy as np

from engine import smooth

BASEBOARD = 924.
STAND = 1002.


def locate(take, first):
    alpha = take.get(first)[0][:, :, 3]
    rows = np.flatnonzero((alpha > 150).sum(1) > 7)
    take.ground = int(rows[-1]) if len(rows) else len(alpha)-1
    strip = alpha[max(0,take.ground-32):take.ground+1]
    cols = np.flatnonzero((strip>140).sum(0)>6)
    take.soles = None
    if len(cols) and 56 < np.ptp(cols) < 255 and take.ground > 1010:
        take.soles = (max(0,int(cols[0])-48), min(alpha.shape[1],int(cols[-1])+49))


def recover(im, take):
    if not take.soles:
        return
    l,r = take.soles
    roi = im[take.ground-155:,l:r]
    # The old neutral-background key treated light ankles as wall and the
    # old shadow between the shoes as foreground. Re-key only below the calf.
    b,g,r = cv.split(roi[:,:,:3].astype('f'))
    skin = smooth((r-b-16)/14)*smooth((r-g-8)/10)
    shoe = smooth((94-g)/27)
    alpha = cv.morphologyEx(np.maximum(skin,shoe),cv.MORPH_CLOSE,
                           cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
    alpha = cv.GaussianBlur(alpha,(5,5),.78)
    mix = smooth(np.arange(len(roi),dtype='f')[:,None]/22)
    roi[:,:,3] = np.rint((1-mix)*roi[:,:,3]+mix*255*alpha)


def protect(im, take, pose, hands):
    """Recover locally missing, warm foreground where landmarks confirm skin."""
    if take.a not in (7,8,9,10):
        return
    _,_,w,x,y=pose
    centers=[(int(x),int(y-.41*w),int(.63*w),int(.85*w),None)]
    for points in hands:
        if not np.isfinite(points).all() or np.ptp(points[:,0])<8:
            continue
        l,t = points.min(0)
        r,b = points.max(0)
        centers.append((round((l+r)*.5),round((t+b)*.5),
                        round((r-l)*.5)+10,round((b-t)*.5)+10,points))
    for cx,cy,rx,ry,p in centers:
        x0,y0=max(0,cx-rx),max(0,cy-ry)
        tile=im[y0:cy+ry,x0:cx+rx]
        if tile.size==0 or tile[:,:,3].min()>244:
            continue
        mask=np.zeros(tile.shape[:2],np.uint8)
        if p is None:
            cv.ellipse(mask,(cx-x0,cy-y0),(int(rx*.83),int(ry*.84)),0,0,360,255,-1)
        else:
            pts=np.rint(p-[x0,y0]).astype('i')
            cv.fillConvexPoly(mask,cv.convexHull(pts[[0,1,2,5,9,13,17]]),255)
            for n in range(1,18,4):
                cv.polylines(mask,[pts[n:n+4]],False,255,10,cv.LINE_AA)
        b,g,r=cv.split(tile[:,:,:3].astype('f'))
        confidence=smooth((r-b-17)/17)*smooth((r-g-6)/11)
        alpha=cv.GaussianBlur(confidence*mask,(5,5),.75)
        tile[:,:,3]=np.maximum(tile[:,:,3],np.rint(alpha).astype('uint8'))


def cast(b, layer, q):
    """Project both soles independently and add a soft shadow away from the key light."""
    floor=round(STAND*q)
    y0,y1=round((STAND-33)*q),min(len(layer),round((STAND+14)*q))
    band=layer[y0:y1,:,3]
    cols=np.flatnonzero((band>154).sum(0)>round(4*q))
    if len(cols)<20 or np.ptp(cols)>240*q:
        return
    center=(int(cols[0])+int(cols[-1]))*.5
    left=max(0,int(cols[0]-90*q)); right=min(b.shape[1],int(cols[-1]+150*q))
    top=round(BASEBOARD*q)
    bottom=min(len(b),round(floor+49*q))
    yy,xx=np.ogrid[top:bottom,left:right]
    yy=yy.astype('f');xx=xx.astype('f')
    d=np.zeros((bottom-top,right-left),'f')
    for side in (cols[cols<center],cols[cols>=center]):
        if len(side)<6:continue
        mid=(side[0]+side[-1])*.5
        w=max(7*q,(side[-1]-side[0]+1)*.5)
        edge=y1-1-(band[:,side]>154)[::-1].argmax(0)
        toe=np.interp(xx[0],side,edge).astype('f')
        d+=.44*np.exp(-.5*((xx-mid)/(.77*w))**4-.5*((yy-toe+q)/(2.2*q))**2)
        d+=.27*np.exp(-.5*((xx-mid-1.4*q)/(.94*w))**2-.5*((yy-floor+9*q)/(8*q))**2)
        d+=.1*np.exp(-.5*((xx-mid-12*q)/(1.42*w))**2-.5*((yy-floor+11*q)/(12*q))**2)
    # The body silhouette casts towards the right rear. This penumbra is
    # deliberately broad; the window is a large area light.
    alpha=cv.resize(layer[:floor,:,3],(180,250),interpolation=cv.INTER_AREA)
    mat=np.float32([[4*q,-.36*q,90*q-left],[0,.20*q,floor-50*q-top]])
    projected=cv.warpAffine(alpha,mat,(right-left,bottom-top))
    d+=cv.GaussianBlur(projected,(0,0),16*q,sigmaY=9*q).astype('f')*(.115/255)
    d*=smooth((yy-top)/(14*q))
    patch=b[top:bottom,left:right]
    patch[:]=np.rint(patch*(1-np.minimum(d,.69)[:,:,None]))

