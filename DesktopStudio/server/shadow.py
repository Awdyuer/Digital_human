"""Contact occlusion anchored to the silhouette, in output pixels."""
import cv2 as cv
import numpy as np


def low_profile(alpha):
    """A top-oblique view of a trainer or power strip rests along the entire
    visible base, including its far edge, not only its lowest image pixel."""
    h,w=alpha.shape
    pad=max(8,round(w*.15))
    shape=(w+2*pad,h+2*pad)
    # Soften the far shadow and keep a narrow, darker contact at every
    # supported edge. Exclude thin wires from the heavy footprint.
    r=max(2,round(.024*min(w,h)))
    solid=cv.morphologyEx(alpha,cv.MORPH_OPEN,cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,)*2))
    dark=np.zeros(shape[::-1],'f')
    for spread,ox,oy,amount in ((.008,.003,.006,.39),(.024,.012,.013,.25),(.044,.044,.009,.20)):
        m=np.float32([[1,0,pad+w*ox],[0,1,pad+w*oy]])
        plane=cv.warpAffine(solid,m,shape)
        dark+=cv.GaussianBlur(plane,(0,0),max(.6,spread*w),sigmaY=max(.6,spread*w*.73))*amount
    return -pad,-pad-h,cv.merge([1-dark]*3)


def field(alpha, floor):
    h, w = alpha.shape
    radius = max(5, int(.063*w))
    pad = 3*radius
    depth = min(h, max(3, round(h*(.26 if floor else .14))))
    mask = alpha[-depth:]> .42
    distance = np.argmax(mask[::-1], axis=0)
    valid = mask.any(0)
    # Contact can sit well above the last row, e.g. the rear feet of a chair.
    contact = np.zeros((depth+2*radius+1, w+2*pad), "f")
    x = np.flatnonzero(valid)
    if floor:
        # Local minima of distance are independent foot tips, not a single stripe.
        profile = np.where(valid, distance, depth).astype("f")[None, :]
        nearest = cv.erode(profile, np.ones((1, max(5, w//9)), "uint8"))[0]
        support = (distance-nearest < max(2, .012*h)) & valid
        x = np.flatnonzero(support)
        density = np.clip(np.exp(-distance[x]/max(1, h*.29)), .42, 1)
    else:
        density = np.exp(-distance[x]/max(1.5, min(.046*h,.035*w)))
    y = radius+depth-distance[x]-1
    contact[y, pad+x] = density
    # Narrow dark core, then a displaced penumbra falling away from the feet.
    def spread(sx, sy, offset, opacity):
        sx, sy = max(1., sx*w), max(.8, sy*w)
        shifted = np.roll(contact, (0, round(offset*w)), axis=(0, 1))
        blurred = cv.GaussianBlur(shifted, (0,0), sx, sigmaY=sy, borderType=cv.BORDER_CONSTANT)
        return np.minimum(blurred*(2.5066*sy), 1.)*opacity
    dark = spread(.012,.005,0,.52) + spread(.046,.018,.017,.31)
    # Project the partially transparent silhouette towards the rear of the plane.
    mat = np.float32([[1., -.095*w/h, pad+.095*w], [0., .052*w/h, radius+depth-.052*w]])
    cast = cv.warpAffine(alpha, mat, (dark.shape[1], dark.shape[0]), flags=cv.INTER_LINEAR)
    dark += cv.GaussianBlur(cast, (0,0), max(1, .038*w), sigmaY=max(1, .017*w))*(.13 if floor else .18)
    return -pad, -radius-depth, cv.merge([1-np.minimum(.66, dark)]*3)


class Shadow:
    """Cache the static hero shot. Keep memory bounded when zooming."""
    def __init__(self, floor, flat=False):
        self.floor = floor
        self.flat = flat
        self.shape = self.value = None

    def __call__(self, b, alpha, x, foot):
        if self.shape != alpha.shape:
            self.shape = alpha.shape
            self.value = low_profile(alpha) if self.flat else field(alpha, self.floor)
        dx, dy, light = self.value
        x, y = x+dx, foot+dy
        l, t = max(0,x), max(0,y)
        r, bottom = min(b.shape[1],x+light.shape[1]), min(len(b),y+len(light))
        area = b[t:bottom,l:r]
        if area.size:
            cv.multiply(area, light[t-y:bottom-y,l-x:r-x], dst=area, dtype=cv.CV_8U)
