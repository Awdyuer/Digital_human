"""Render only the part of a tracked take visible behind the desk."""
import cv2 as cv
import numpy as np

from engine import grid,smooth


def window(geometry, floor):
    s,x,y=geometry
    edge=1026 if floor else 795
    return (max(0,int(-x/s)-12),max(0,int(-y/s)-12),
            min(720,int((720-x)/s)+13),min(1260,int((edge-y)/s)+13))


def interpolate(take,b,d,k,z):
    l,t,r,h=take.viewport
    # The actor has an exact alpha matte. Keep a flow margin for the
    # maximum displacement in either frame; ignore JPEG specks in empty air.
    a=cv.extractChannel(b[t:h,l:r],3)
    c=cv.extractChannel(d[t:h,l:r],3)
    x,y,w,v=cv.boundingRect(cv.max(a,c))
    if w and v:
        pad=36
        l,r=max(l,l+x-pad),min(r,l+x+w+pad)
        t,h=max(t,t+y-pad),min(h,t+y+v+pad)
    result=np.zeros_like(b)
    coords=grid()[t:h,l:r]
    def warp(frame,idx,weight):
        step=take.flow[k,idx].astype('f')*float(-.25*weight)
        # Crop the low-res grid only at complete native scale cells. Y
        # needs all rows to retain the 1276/80 centre convention.
        x0=max(0,(l+8)//16-1)
        x1=min(46,(r+8)//16+2)
        start=l+8-x0*16
        field=cv.resize(step[:,x0:x1],((x1-x0)*16,1276))[t+8:h+8,start:start+r-l]
        field+=coords
        return cv.remap(frame,field,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    a=warp(b,0,z)
    c=warp(d,1,1-z)
    mix=float(smooth(z))
    cv.addWeighted(a,1-mix,c,mix,0,dst=result[t:h,l:r])
    return result


def project(im,scale,dx,dy,width,height):
    # Do not apply a cubic resample across the entire empty half of a
    # vertical canvas when the presenter is on one side.
    x,y,w,h=cv.boundingRect(cv.inRange(cv.extractChannel(im,3),6,255))
    l=max(0,int(scale*x+dx)-6)
    top=max(0,int(scale*y+dy)-6)
    r=min(width,int(scale*(x+w)+dx)+7)
    bottom=min(height,int(scale*(y+h)+dy)+7)
    if not w or not h or r<=l or bottom<=top:
        l,top,r,bottom=0,0,width,height
    layer=np.zeros((height,width,4),'uint8')
    mat=np.float32([[scale,0,dx-l],[0,scale,dy-top]])
    cv.warpAffine(im,mat,(r-l,bottom-top),dst=layer[top:bottom,l:r],flags=cv.INTER_CUBIC)
    return layer,np.s_[top:bottom,l:r]


def composite(b,layer,area,floor):
    tile=layer[area]
    under=b[area]
    a=cv.extractChannel(tile,3)
    if not floor:
        # Broad, low-contrast wall shadow. Under the desk it would need a
        # different plane; do not project a silhouette through the tabletop.
        small=cv.resize(cv.extractChannel(layer,3),(108,119),interpolation=cv.INTER_AREA)
        blur=cv.GaussianBlur(small,(0,0),4.2)
        blur=cv.warpAffine(blur,np.float32([[1,0,4],[0,1,1.7]]),(108,119))
        shadow=255-cv.resize((blur*.074).astype('uint8'),(b.shape[1],len(layer)))
        cv.multiply(b[:len(layer)],cv.merge([shadow]*3),dst=b[:len(layer)],scale=1./255)
    alpha=a.astype('f')/255
    cv.blendLinear(cv.cvtColor(tile,cv.COLOR_BGRA2BGR),under,alpha,1-alpha,dst=under)

