"""Per-action rest poses and skin-aware lip blending. All maps run on CPU."""
import cv2 as cv
import numpy as np

import json
from engine import A, smooth
from articulation import SpeechFrames, detail
from face_pose import track_for, ROLL, LEFT, RIGHT, TRUST, NEUTRAL, SOURCE_WIDTH
from linkage import Motion
from lip_fit import Fit,skin_mix,cover_shadow,observe,seal_uv,sharpen_mouth

# New neutral frames are picked from the same source as the driven lip contour.
CLOSED = NEUTRAL.copy()
CLOSED.update({int(k):v['neutral'] for k,v in json.loads((A/'actions12.json').read_text('utf8')).items()})


def tilt(p):
    return float(np.clip((p[21]-p[1])/max(.18,p[20]-p[0]), -.37, .37))

def side_scales(yaw,left,right,live=0.):
    """Near and far half-widths in the common, untilted face plane."""
    # The current image already carries foreshortening. Apply only the
    # residual projection when it has a large share of the network input.
    amount=float(smooth((abs(yaw)-.038)/.175))*(1.-.48*live)
    half=np.clip([left,right],.102,.244)
    # Preserve measured asymmetry. At extreme yaw never collapse the
    # occluded teeth into a line, even with uncertain corner detection.
    return .192+amount*(half-.192)


def profile_projection(yaw,center,sides):
    # On an oblique face the seam and the far corner approach each other.
    # Project them together, keeping the midline inside the visible cheek.
    turn=float(smooth((abs(yaw)-.265)/.335))
    if not turn:return center,sides
    result=sides.copy()
    far=int(yaw>0)
    result[far]*=1.-.158*turn
    center+=turn*(-.012*np.sign(yaw)-center)
    return center,result


def opening(out):
    """Location of red-lip ridges in the common 144-unit face coordinates."""
    n=len(out)
    patch=cv.resize(out[round(.19*n):round(.53*n),round(.432*n):round(.568*n)],
                    (20,49),interpolation=cv.INTER_AREA)
    chroma=(patch[:,:,2]-patch[:,:,1]).mean(1)
    def ridge(a,b):
        z=chroma[a:b]
        weights=np.exp((z-z.max())*.28)
        return 27.5+a+float(np.dot(weights,np.arange(len(z)))/weights.sum())
    up,down=ridge(4,22),ridge(23,47)
    return float(np.clip((down-up-8.7)/10,0,1)),float(np.clip((up+down)*.5-49.,-2.8,3.4))


def occlude(pred,dx,dy,seal,fricative):
    # During a seal, cover the last enamel pixels with their adjacent lip
    # margins. Do not fade the whole mouth or manufacture an extra tooth row.
    if seal<.08 and fricative<.08:return
    area=(abs(dx)<.152)&(abs(dy)<.062)
    x,y,w,h=cv.boundingRect(area.astype('uint8'))
    if min(w,h)<5:return
    r=np.s_[y:y+h,x:x+w]
    tile=pred[r]
    rel=dy[r]
    shade=tile[:,:,2]-tile[:,:,1]
    enamel=smooth((tile[:,:,1]-85)/55)*smooth((46-shade)/26)
    edge=smooth((.153-abs(np.broadcast_to(dx,dy.shape)[r]))/.049)
    limit=smooth((.061-abs(rel))/.024)*edge
    amount=smooth((seal-.24)/.67)
    # /f/ and /v/ use the lower lip alone.
    cover=limit*enamel*np.maximum(amount,fricative*.52*smooth((rel+.006)/.022))
    ys,xs=np.indices((h,w),dtype='f')
    source=np.where(rel<.001,ys-.32*h,ys+.32*h).astype('f')
    border=cv.remap(tile,xs,source,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    tile+=(border-tile)*cover[:,:,None]


class LipBlend(SpeechFrames):
    def __init__(self, take):
        super().__init__(take)
        self.motion=Motion(take.a)
        self.fit=Fit()
        self.state=None
        self.live_rest = 7 <= take.a <= 10
        start=min(239,max(0,int(take.start*24)))
        end=min(240,start+max(1,int(np.ceil(getattr(take,'length',10.)*24))))
        self.pose_risk=float(np.percentile(abs(take.lip[start:end,40]),93))
        index = CLOSED[take.a]
        ref, (_,_,w,x,y) = take.get(index)
        self.pose = take.lip[index].astype("f")
        take.face_track=track_for(take.a)
        self.ref_key=None
        self.span=None
        self.live_share=0.
        if take.face_track is not None:
            k=min(238,index)
            box,rp=take.face_track.sample(k,index-k,take.anchor)
            self.ref_key=(box[3]-x+w//2,box[4]-y+round(.35*w),box[2],rp[ROLL])
        self.neutral = ref[y-w//3:y+w//3+1, x-w//2:x+w//2+1,:3].copy()
        self.origin = (w//2, w//3, w)
        self.ref_input = ref[y-round(.35*w):y-round(.35*w)+w,x-w//2:x-w//2+w,:3].copy()
        self.input = cv.resize(self.ref_input, (152,152))[4:-4,4:-4]
        self.correction = None
        self.cue=np.zeros(6,dtype='f')
        self.opening=0.
        self.seam=0.
        self.closed_input=None
        self.closed_points=None
        self.used_neutral_mesh=False

    def projected_rest(self,p):
        # Canonical is applied once when the decoder is chosen. A long
        # pause only changes the receiving face, never the donor lips.
        if self.closed_input is not self.input:
            self.closed_points=observe(self.input)
            self.closed_input=self.input
        fit=Fit()
        fit.update(0.,p,self.closed_points,self.state,np.zeros(6,'f'),False,0.)
        return fit if fit.active else None

    def reference(self, src, frontal, p, risk):
        # Preserve the actual take's skin and expression on open-mouth frames.
        # Only borrow the frontal input for distinctly non-frontal frames.
        side = .24*float(smooth((abs(p[40])-.22)/.31))
        neutral = cv.addWeighted(self.input, 1-side, frontal, side, 0)
        # The native model sees closed references at training time. Anchor
        # front-facing identity to this take without moving its tracked pose.
        if len(p)>TRUST and self.ref_key is not None:
            # Inputs now have the same roll and scale. Reduce identity
            # anchoring as the live pose leaves the neutral view.
            change=abs(float(p[40]-self.pose[40]))+.85*abs(float(p[ROLL]-self.ref_key[3]))
            if self.live_rest:
                identity=.34-.23*smooth(change/.126)
                risk=max(identity,risk*.56)
            else:
                risk=max(.08,risk)
                if len(p)>SOURCE_WIDTH:
                    # The source may be halfway through a different word.
                    # Only the cheek, nose and illumination outside the mouth
                    # come from the live frame. Keep a single closed identity.
                    n=len(src)
                    yy,xx=np.ogrid[:n,:n]
                    radius=((xx+.5-n*.5)/(.263*n))**2+((yy+.5-.385*n)/(.213*n))**2
                    # The moving lower jaw also leaked the old phoneme
                    # through the network's unmasked reference channels.
                    jaw=smooth((yy/n-.28)/.26)*smooth((.49-abs(xx/n-.5))/.19)
                    native=(1.-float(risk))*float(p[TRUST])*smooth((radius-1.)/.68)*(1.-.91*jaw)
                    self.live_share=0.
                    return cv.blendLinear(src,neutral,native.astype('f'),(1.-native).astype('f'))
            risk=max(float(risk),1.-float(p[TRUST]))
            self.live_share=1.-risk
        elif self.live_rest and len(src)==192:
            distance=abs(float(p[40]-self.pose[40]))
            anchor=.61*(1-smooth((distance-.035)/.17))
            risk=max(risk,anchor)
        return cv.addWeighted(src, 1-risk, neutral, risk, 0)

    def blend(self, roi, px, py, p, risk, out, rest):
        self.used_neutral_mesh=False
        # The replacement takes are already closed. Preserve the original
        # expression and fine lip texture through a pause, even during a turn.
        if self.live_rest and out is None:
            return
        tracked=len(p)>TRUST
        w = self.span if tracked and self.span is not None else len(roi)
        extent=len(roi)
        # Restrict float maps to the lips and the two cheek strips.
        l,r=max(0,round(px-.37*w)),min(extent,round(px+.37*w)+1)
        top,bottom=max(0,round(py-.26*w)),min(extent,round(py+.29*w)+1)
        roi=roi[top:bottom,l:r]
        px,py=px-l,py-top
        xx = (np.arange(roi.shape[1],dtype="f")[None,:]-px)/w
        yy = (np.arange(len(roi),dtype="f")[:,None]-py)/w
        yaw = p[40]
        turn = smooth((abs(yaw)-.058)/.253)
        slope = tilt(p)
        if tracked:
            # Rotate into head space *before* applying pronunciation and
            # perspective. The final remap samples the decoder only once.
            c,s=np.cos(p[ROLL]),np.sin(p[ROLL])
            xx,yy=c*xx+s*yy,c*yy-s*xx
            slope=0.
        # Pin to the philtrum and both corners. A turn moves the visible
        # mouth centre asymmetrically; a symmetric squeeze drags it sideways.
        center = float(np.clip(.68*p[10]+.18*p[30]+.07*(p[0]+p[20]),-.05,.05))
        # Do not squeeze the driven mouth just because the original actor
        # pronounced a rounded vowel. Only compensate for real foreshortening.
        widths = np.clip([center-p[0], p[20]-center], .056, .253)
        sides = .192 + turn*(widths-.192)
        if tracked:
            center=float(np.clip(center,-.023,.023))*turn
            sides=side_scales(yaw,p[LEFT],p[RIGHT],self.live_share)
        # At the limit of a profile, landmark uncertainty can compress
        # all the far-side teeth into a vertical streak. Keep a small
        # perspective floor, without shifting the tracked mouth centre.
        extreme=smooth((abs(yaw)-.31)/.24)
        if extreme:
            sides+=extreme*(np.clip(sides,.086,.243)-sides)
        if tracked:
            center,sides=profile_projection(yaw,center,sides)
        dx = xx-center
        closed_fit=None
        if not self.live_rest and rest>.18 and self.state is not None:
            closed_fit=self.projected_rest(p)
        if closed_fit is not None and (out is None or rest>.98):
            self.used_neutral_mesh=out is None
            out=None
            rest=1.
        fit=closed_fit if out is None else self.fit
        fitted=fit is not None and fit.active
        if fitted:
            center=fit.dst[1,0]
            dx=xx-center
            sides=np.clip([center-fit.dst[0,0],fit.dst[2,0]-center],.07,.29)
        bilabial,rounded,wide,fricative,spread,hiss=self.cue
        strength=(1-.72*turn)*(1-rest)
        seal=rest
        if out is not None:
            scale = out.shape[0]/144
            adjust=1. if tracked else max(float(risk),float(turn))
            # A smooth centre line avoids a hard kink across the front teeth.
            if fitted:
                a,b=fit.map(xx,yy)
                u=71.5+152*a
                v=48.7+152*b
            else:
                join=smooth(.5+dx/.097)
                factor=(sides[0]*(1-join)+sides[1]*join)/.192
                u = 71.5+152*(xx-adjust*center)/(1+adjust*(factor-1))
                v = 48.7+152*(yy-adjust*slope*dx)
            if extreme:
                v += 152*extreme*.38*(yy-slope*dx-.012)*smooth((np.sign(yaw)*dx+.012)/.13)
            dy=yy-slope*dx
            state=self.state
            amount,mid=opening(out) if state is None else (min(1.5,state.gap*14.),0.)
            # Only correct a residual gap. If the model is already closing,
            # trust its natural contact and release over the estimated phone.
            falling=max(0.,self.opening-amount)
            residual=smooth((amount-.065)/.48)*(1-.67*smooth(falling/.48))
            seal=rest if state is not None else max(rest,.44*bilabial*strength*residual)
            self.opening+=.65*(amount-self.opening)
            self.seam+=.54*(mid-self.seam)
            lane=smooth((.216-abs(dx))/.095)*smooth((.16-abs(dy))/.068)
            if state is not None:
                # Subtract the excess only once. Conserve the contour and
                # central axis of the actual vowel on both sides of the seam.
                contact=bilabial*smooth((.045-state.gap)/.025)
                softness=max(.012,.019+min(0.,state.squeeze)*.5) if state.squeeze<0 else .019-.010*contact
                v+=lane*(76.*state.squeeze)*np.tanh(dy/softness)
                if not fitted:
                    edge=smooth((abs(dx)-.081)/.101)*smooth((.29-abs(dx))/.086)
                    edge*=smooth(1.-((dy+.024)/.129)**2)
                    u-=152.*.0095*state.corner*np.sign(dx)*edge
                    v+=152.*.009*state.corner*edge
            # Shrink the cavity before restoring the original closed lips.
            # A smooth asymmetric warp leaves the corners and philtrum intact.
            if fitted and seal>.002:
                v=seal_uv(u,v,fit.points,seal)
            elif seal>.002:
                cover=(.77*seal+.23*smooth(seal))
                offset=(5.15*self.opening+.53)*np.tanh(dy/.010)+self.seam
                v+=lane*cover*offset
            if strength>.001:
                u=u+lane*strength*dx*152*(.063*rounded-.027*spread)
                v+=lane*strength*(np.tanh(dy/.025)*(.56*hiss-.78*wide-.29*rounded)
                                  +1.12*fricative*smooth((dy+.009)/.034))
            sample_x=np.broadcast_to((u+.5)*scale-.5, roi.shape[:2]).astype("f")
            sample_y=((v+.5)*scale-.5).astype("f")
            pred=cv.remap(out,sample_x,sample_y,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
            cover=smooth((seal-.39)/.53) if fitted else seal
            occlude(pred,dx,dy,max(cover,1.65*state.pressure) if state else cover,fricative*strength)
        # The oral cavity must narrow before skin or teeth are crossfaded.
        # Otherwise an almost unmodified row of teeth turns translucent.
        join=smooth((rest-.56)/.42) if fitted else smooth((rest-.18)/.82)
        if self.live_rest and rest > 0:
            pred += (roi-pred)*join
        elif closed_fit is not None:
            a,b=closed_fit.map(xx,yy)
            zoom=len(self.input)/144.
            ru=((72.+152.*a)*zoom-.5).astype('f')
            rv=((49.2+152.*b)*zoom-.5).astype('f')
            closed=cv.remap(self.input,ru,rv,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).astype('f')
            if out is None:
                pred=closed
                out=self.input
                scale,sample_x,sample_y=zoom,ru,rv
            else:
                pred+=(closed-pred)*join
        elif rest > 0:
            origin_x, origin_y, span = self.origin
            ref = self.pose
            offset = .7*ref[10]
            rx = dx*np.where(dx<0, (offset-ref[0])/sides[0], (ref[20]-offset)/sides[1])
            ry = yy-slope*dx+tilt(ref)*rx
            ru = np.broadcast_to(origin_x+span*(rx+offset), roi.shape[:2])
            closed = cv.remap(self.neutral, ru.astype("f"), (origin_y+span*ry).astype("f"),
                              cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE).astype("f")
            if out is None:
                pred = closed
            else:
                # Let the lips meet before the teeth fade, keeping skin stable.
                pred += (closed-pred)*smooth((rest-.18)/.82)

        # Union of moving source contour and generated lips. Erase the entire
        # old lip outline, retain pores, chin and nasolabial folds outside it.
        ring = np.rint(p[:40].reshape(-1,2)*w + [px,py]).astype("i")
        mask = np.zeros(roi.shape[:2], "uint8")
        cv.fillPoly(mask, [ring], 255)
        lane = (abs(yy-slope*dx) < .152) & (dx > -sides[0]-.018) & (dx < sides[1]+.018)
        pigment = (pred[:,:,2]-pred[:,:,1] > 44) & lane
        oval = (dx/np.where(dx<0,*sides))**2+((yy-.014-slope*dx)/(.104-.036*rest))**2
        if fitted:
            native=mask>0
            # Send the observed mouth through the very same UVs as the
            # rendered pixels, including the bilabial and rounding warps.
            contour=np.zeros(out.shape[:2],'uint8')
            lip=(fit.points[:20]*152.+[72.,49.2])*scale-.5
            cv.fillPoly(contour,[np.rint(lip*16).astype('i')],255,shift=4)
            driven=cv.remap(contour,sample_x,sample_y,cv.INTER_LINEAR)>64
            if not self.live_rest:
                native=cover_shadow(native,driven,w)
                mask[native]=255
            mask[driven | (pigment & (oval<1.35))]=255
            # A narrow vowel can expose a much wider recorded smile. Cover
            # those corners fully before tapering into neighbouring skin.
            origin=cv.distanceTransform((~native).astype('uint8'),cv.DIST_L2,3)
            outside=cv.distanceTransform((mask==0).astype('uint8'),cv.DIST_L2,3)
            cushion=.016+.017*smooth((abs(xx)-.122)/.066)
            alpha=np.maximum(smooth((cushion+.034-origin/w)/.034),
                             smooth((.040-outside/w)/.035))
            alpha*=smooth((yy-fit.nose_y+self.state.shift-.008)/.037)
        else:
            mask[pigment | (oval<1)]=255
            r=max(2,round(.033*w))
            core = cv.dilate(mask, cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,2*r+1)))
            alpha = cv.GaussianBlur(core.astype("f"), (0,0), max(1,.017*w))/255
            alpha *= smooth((yy-min(p[41]+.01,p[11]-.045))/.041)
        alpha *= smooth(np.minimum(dx+max(widths[0],sides[0])+.088,
                                  max(widths[1],sides[1])-dx+.088)/.046)

        # Low-frequency skin transfer, sampled on both cheeks outside the
        # lips. Correct asymmetric lighting without tinting teeth white/pink.
        delta = roi-pred
        colors = []
        for side in (-1, 1):
            zone = (side*dx>.238)&(side*dx<.31)&(abs(yy)<.092)&(mask==0)
            colors.append(np.clip(delta[zone].mean(0), -22, 22) if zone.any() else np.zeros(3))
        values = np.asarray(colors,dtype="f")
        if self.correction is None:
            self.correction = values
        self.correction += .42*(values-self.correction)
        weight = smooth(.5+dx/.49).astype("f")[:,:,None]
        correction = self.correction[0]*(1-weight)+self.correction[1]*weight
        if fitted:
            # Correct the rim without shifting enamel and lip colour by
            # the full skin balance. Avoid a visible tint change at release.
            tint=.49+.51*smooth((oval-.59)/.63)
            pred+=correction*tint[:,:,None]*(1.-rest)
            detail(pred,oval,turn,rest)
            # Recover a small amount of decoder edge detail without sharpening
            # the surrounding skin or changing a closed-mouth pause.
            crisp=smooth((1.18-oval)/.42)*(1.-rest)
            pred=sharpen_mouth(pred,crisp,.15*(1.-.35*turn))
            far=None
            if extreme>.004:
                # The profile donor in classic takes is sharper than the
                # turned, motion-softened source. Match its optical edge.
                far=extreme*smooth((np.sign(yaw)*dx+.048)/.092)
                if not self.live_rest:
                    far*=smooth((.136-abs(yy-.002))/.057)
                    sigma=max(.7,.0051*w)
                    pred+=.74*extreme*(cv.GaussianBlur(pred,(0,0),sigma)-pred)
            roi[:]=skin_mix(roi,pred,driven,native,alpha,w,far)
            return
        pred += correction*(.55+.45*smooth((oval-.68)/.72).astype("f")[:,:,None])
        # The lip outline can undershoot the real smile corners by a few
        # pixels. Do not reintroduce that crease through the detail layer.
        detail(pred,oval,turn,rest)
        band = (core==0).astype("f")*alpha
        # Transfer actual fine detail only onto skin, never the original teeth.
        residual = cv.subtract(roi, cv.GaussianBlur(roi,(0,0),max(1,.009*w)),dtype=cv.CV_32F)
        pred += residual*band[:,:,None]
        roi[:] = np.clip(roi+(pred-roi)*alpha[:,:,None]+.5, 0, 255)
