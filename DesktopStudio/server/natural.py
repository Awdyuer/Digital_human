"""CPU speech animation, with one visual decoder per camera shot."""
from functools import lru_cache
import cv2 as cv
import numpy as np

from engine import feature_net,net,asset,smooth
from phonetics import rest_curve,cue_plan
from lips import tilt
from face_pose import canonical, ROLL, CHIN, TRUST, SOURCE_WIDTH
from articulation import protection, acoustic_curve
from linkage import articulate, readout, oral_detail

def model_size(cfg, face_width_1080=None):
    if not cfg.get('detail',True):return 144
    quality=cfg.get('lip_quality','auto')
    # A wide shot projects a face no larger than the light decoder's crop.
    # Use the output framing, since a full-length take may be strongly zoomed.
    wide=face_width_1080 is not None and face_width_1080<=192
    return 192 if quality=='light' or (quality=='auto' and wide) else 256


@lru_cache(3)
def visual(size):
    return net('feathertalk_'+str(size))

def jaw_warp(tile,x,y,span,slope,yaw,amount,chin=None):
    """Deform the original chin and inner cheek only; keep the head silhouette."""
    if amount<=.015:return
    w=span
    l=max(0,round(x-.37*w));r=min(tile.shape[1],round(x+.37*w))
    a=max(0,round(y-.02*w));b=min(tile.shape[0],round(y+.48*w))
    if b-a<8 or r-l<8:return
    roi=tile[a:b,l:r]
    yy,xx=np.indices(roi.shape[:2],dtype='f')
    u=(xx+l-x)/w
    v=(yy+a-y)/w-slope*u
    # The decoder already moved the lower lip. Start below its outer ridge.
    band=smooth((v-.126)/.116)*smooth((.45-v)/.16)
    if chin is not None:
        band*=smooth((chin+.025-v)/.082)
    band*=smooth((.348-abs(u+.12*yaw))/.208)
    delta=band*min(.011*w,2.2)*amount
    # The matte and neck must stay registered to the original take.
    patch=cv.remap(roi,(xx+delta*(slope+.21*yaw)).astype('f'),(yy-delta).astype('f'),
                   cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    roi[:,:,:3]=patch[:,:,:3]

def cheek_warp(tile,x,y,span,angle,yaw,opening,spread):
    """Move the two cheek folds with the jaw, outside the lip contour."""
    if max(opening,spread)<.02:return
    c,s=float(np.cos(angle)),float(np.sin(angle))
    for side in (-1,1):
        cx=x+side*.288*span*c
        cy=y+side*.288*span*s
        l=max(0,round(cx-.145*span));r=min(tile.shape[1],round(cx+.145*span))
        a=max(0,round(cy-.155*span));b=min(tile.shape[0],round(cy+.198*span))
        if r-l<4 or b-a<4:continue
        patch=tile[a:b,l:r,:3]
        yy,xx=np.indices(patch.shape[:2],dtype='f')
        u=(xx+l-x)/span;v=(yy+a-y)/span
        h=side*(c*u+s*v);j=c*v-s*u
        band=smooth((h-.224)/.065)*smooth((.38-h)/.084)*smooth(1-((j-.016)/.134)**2)
        band*=min(span*.0045,1.1)*float(np.clip(1.-side*yaw*2.,.25,1.))
        dx=side*(.68*spread+.29*opening)
        dy=.57*opening-.87*spread
        patch[:]=cv.remap(patch,(xx-band*(dx*c-dy*s)).astype('f'),(yy-band*(dx*s+dy*c)).astype('f'),
                          cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)

class NaturalMouth:
    subpixel=True
    def __init__(self,pcm,cfg):
        self.blender=None
        self.prev=None
        self.cfg=cfg
        self.shot=None
        self.size=model_size(cfg)
        wave=(pcm-pcm.mean())/max(pcm.std(),1.e-5)
        # The first and last 400 ms need acoustic context too. Encode
        # silence in waveform space so attention sees valid HuBERT vectors.
        padded=np.pad(wave,(6400,7360))
        encoder=feature_net()
        self.feat=encoder.run(None,{'waveform':padded[None]})[0].reshape(-1,1024)
        self.feat=acoustic_curve(self.feat)
        self.frontal=asset('frontal.jpg')
        self.ref=self.crop(self.frontal)
        power=np.sqrt(np.mean(np.pad(pcm,(0,-len(pcm)%160)).reshape(-1,160)**2,axis=1))
        self.rest=rest_curve(power)
        self.cues,count=cue_plan(power,cfg)
        self.guard=protection(power,self.cues,self.rest)
        self.level=cv.GaussianBlur(np.clip(power/max(.006,np.percentile(power,89)),0,1)[:,None],
                                   (1,17),3.1,borderType=cv.BORDER_REPLICATE).ravel()
        self.report=cfg['_mouth']={'model':f'feathertalk_{self.size}','phoneticCues':count,
                       'trackedFrames':0,'fallbackFrames':0,'follow':'face-1.8',
                       'linkedFrames':0,'neutralizedFrames':0,'protectedFrames':0,
                       'inferences':0,'tweens':0,'limitedFrames':0,'oralFrames':0,
                       'timing':'kokoro' if count else 'audio','provider':encoder.get_providers()[0],
                       'shots':[],'skippedFrames':0}
    @property
    def net(self):
        # Don't load 256 up front on a wide-only job. The process cache keeps
        # the same CPU sessions across inserts, shot changes and queued jobs.
        return visual(self.size)
    def mark_shot(self,start,end,action):
        if self.shot is None or self.shot['start']!=start:
            self.shot=dict(start=start,end=end,action=action,model=None,frames=0,inferences=0)
            self.report['shots'].append(self.shot)
            if action==6:
                # No predictor, jaw motion, or temporal state on a product cut.
                self.blender=self.prev=None
        self.shot['frames']+=1
        if action==6:self.report['skippedFrames']+=1
    def select_shot(self,face_width_1080):
        # Lock the choice at the cut. Zoom, nods and small tracking fluctuations
        # must never change the resolution of a decoder's interpolation history.
        size=model_size(self.cfg,face_width_1080)
        if size!=self.size:
            self.size=size
            self.ref=self.crop(self.frontal)
        model=f'feathertalk_{self.size}'
        self.shot.update(model=model,faceWidth1080=round(float(face_width_1080),1))
        self.report['model']=('mixed' if any(s['model'] not in (None,model)
                                             for s in self.report['shots']) else model)
    def crop(self,img):
        border=round(self.size/36)
        n=self.size+2*border
        return cv.resize(img,(n,n))[border:-border,border:-border]
    def infer(self,current,t):
        n=self.size
        mask=current.copy()
        if n==256:mask[7:239,7:247]=0
        elif n==192:mask[5:179,5:185]=0
        else:mask[4:134,4:139]=0
        data=np.dstack((current,mask)).transpose(2,0,1)[None].astype('f')/255.
        k=min(len(self.feat)-40,max(0,round(t*50)))
        out=self.net.run(None,{'input':data,'audio':self.feat[k:k+40][None].astype('f',copy=False)})[0]
        return out[0].transpose(1,2,0)*255.
    def linked(self,frame,roi,x,y,span,mx,my,p,t,risk,out,rest):
        blend=self.blender
        shape=readout(out) if out is not None else (0.,.38,-.03)
        before=blend.motion.limited
        state=blend.motion.advance(t,shape,blend.cue,rest,span,float(p[40]))
        self.report['limitedFrames']+=blend.motion.limited-before
        self.report['linkedFrames']+=1
        if not blend.live_rest:self.report['neutralizedFrames']+=1
        blend.state=state
        q=articulate(frame,mx,my,span,p,state)
        shift=state.shift*float(p[TRUST])
        sx,sy=-float(np.sin(p[ROLL]))*shift,float(np.cos(p[ROLL]))*shift
        if shift:
            q=q.copy()
            q[:40].reshape(-1,2)[:]-=[sx,sy]
            q[41]-=sy
        enhanced=oral_detail(out,state.gap,rest,float(p[40]))
        if enhanced is not out:self.report['oralFrames']+=1
        blend.blend(roi,mx-x+sx*span,my-y+sy*span,q,risk,enhanced,rest)
    def draw(self,b,geo,p,t):
        _,_,span,mx,my=geo
        w=min(round(span),*b.shape[:2])
        x=max(0,min(b.shape[1]-w,round(mx)-w//2))
        y=max(0,min(b.shape[0]-w,round(my)-round(.35*w)))
        roi=b[y:y+w,x:x+w,:3]
        yaw=float(p[40])
        risk=max(smooth((abs(yaw)-.115)/.18),smooth((-.084-p[11])/.044))
        i=min(len(self.rest)-1,round(100*t))
        rest=float(self.rest[i])
        cue=self.cues[i]
        blend=self.blender
        tracked=len(p)>TRUST and blend.ref_key is not None
        self.report['trackedFrames' if tracked else 'fallbackFrames']+=1
        blend.span=float(span) if tracked else None
        if self.prev is not blend:
            self.prev=blend
            if self.shot is not None:self.select_shot(span*1080/b.shape[1])
            blend.input=(canonical(blend.ref_input,*blend.ref_key,self.size)
                         if tracked else self.crop(blend.ref_input))
            self.jaw=self.spread=0.
        blend.cue=cue
        linked=tracked and len(p)>SOURCE_WIDTH
        blend.state=None
        if rest>=.998:
            blend.ahead=blend.last=None
            blend.opening=blend.seam=0.
            if linked:self.linked(b,roi,x,y,span,mx,my,p,t,risk,None,1.)
            else:blend.blend(roi,mx-x,my-y,p,risk,None,1.)
            self.jaw=self.spread=0.
            return
        # Align the input crop. LipBlend samples the prediction directly
        # at the fractional centre on the final canvas, without filtering skin.
        if tracked:
            visual_input=canonical(roi,mx-x,my-y,span,p[ROLL],self.size)
        else:
            fx,fy=mx-round(mx),my-round(my)
            aligned=roi
            if max(abs(fx),abs(fy))>.015:
                aligned=cv.warpAffine(roi,np.float32([[1,0,fx],[0,1,fy]]),(w,w),
                                      flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP,
                                      borderMode=cv.BORDER_REPLICATE)
            visual_input=self.crop(aligned)
        current=blend.reference(visual_input,self.ref,p,risk)
        steps,tweens,protected=blend.steps,blend.tweens,blend.protected
        out=blend.predict(self,current,p,t,rest)
        self.report['inferences']+=blend.steps-steps
        if self.shot is not None:self.shot['inferences']+=blend.steps-steps
        self.report['tweens']+=blend.tweens-tweens
        self.report['protectedFrames']+=blend.protected-protected
        if linked:
            return self.linked(b,roi,x,y,span,mx,my,p,t,risk,out,rest)
        blend.blend(roi,mx-x,my-y,p,risk,out,rest)
        # Drive the chin from the emitted mouth, local stress and vowel.
        # Smooth the jaw alone. A lip seal should stay crisp on a short /p/.
        opening=float(np.clip(.54*blend.opening+.38*self.level[i]+.25*cue[2]+.045*cue[1],0,1))
        opening*=(1.-.77*cue[0])*(1.-smooth((abs(yaw)-.105)/.27))
        self.jaw+=.32*(opening-self.jaw)
        if tracked:
            spread=float(np.clip(cue[4]+.28*cue[2]-.35*cue[1],0,1))
            self.spread+=.36*(spread-self.spread)
            drive=(1.-rest)*float(p[TRUST])
            jaw_warp(b,mx,my,span,float(np.tan(p[ROLL])),yaw,self.jaw*drive,float(p[CHIN]))
            cheek_warp(b,mx,my,span,p[ROLL],yaw,self.jaw*drive,
                       self.spread*drive*(1.-smooth((abs(yaw)-.13)/.18)))
        else:
            jaw_warp(b,mx,my,w,tilt(p),yaw,self.jaw*(1.-rest))

