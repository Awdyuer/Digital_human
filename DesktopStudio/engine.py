import os, sys, re, struct, subprocess, tempfile, json, time, wave, uuid, errno
from pathlib import Path
from functools import lru_cache
import cv2 as cv
import numpy as np
if (Path(__file__).parent/'gpu_deps').is_dir():sys.path.insert(0,str(Path(__file__).parent/'gpu_deps'))
import onnxruntime as ort
from PIL import Image,ImageDraw,ImageFont,ImageOps

ROOT=Path(__file__).resolve().parent
A=ROOT/'assets' if (ROOT/'assets').is_dir() else ROOT.parent/'FeatherPocket/V0625/assets'
FF=ROOT/'ffmpeg.exe' if (ROOT/'ffmpeg.exe').exists() else next((ROOT/'gpu_deps/imageio_ffmpeg/binaries').glob('*.exe'), ROOT.parent/'.offline/bin/ffmpeg.exe')
DEMO=ROOT/'shoe.png' if (ROOT/'shoe.png').exists() else ROOT.parent/'FeatherPocket/V0624/results/new/shoe.png'
MIX={'经典棚拍':[0,3,2,1,5,4],'自然讲解':[9,14,12,7,18,16],'左右展示':[7,8,17,3,15,10],
     '近景推荐':[11,14,15,12,18,16],'卖点拆解':[12,17,2,18,8,15],'活力开场':[0,11,9,14,7,4],'下单引导':[14,13,8,12,16,5]}
SINGLE=dict(zip('挥手开场 左托展示 强调卖点 双掌托底 点赞推荐 下方引导 右站左展 左站右展 轻移迎宾 侧身回眸 挑眉开场 掌心讲解 前倾下扫 向前递掌 双手框景 舒展收尾 交替比较 低位展示'.split(),[*range(6),*range(7,19)]))
THREADS = max(1, min(16, int(os.getenv('STUDIO_THREADS', '3'))))
cv.setNumThreads(THREADS)
if os.getenv('STUDIO_FFMPEG'):
    FF = Path(os.environ['STUDIO_FFMPEG'])

def net(name,gpu=False):
    opt=ort.SessionOptions();opt.intra_op_num_threads=THREADS
    if not gpu and (ROOT/'viewport.py').exists():
        # In a CPU-quota container, idle spin consumes the next cgroup slice
        # needed by OpenCV, TTS or x264. Yield immediately between inferences.
        opt.add_session_config_entry("session.intra_op.allow_spinning","0")
        opt.add_session_config_entry("session.inter_op.allow_spinning","0")
    path=A/(name+'.onnx')
    if name=='lip_detail' and not path.exists():path=ROOT/'lip_detail03.onnx'
    providers=['CPUExecutionProvider']
    if gpu and 'DmlExecutionProvider' in ort.get_available_providers():
        opt.enable_mem_pattern=False
        opt.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
        opt.log_severity_level=3
        providers.insert(0,('DmlExecutionProvider',{'device_id':0}))
    return ort.InferenceSession(str(path),opt,providers=providers)
@lru_cache(4)
def networks(gpu,hd):
    return net('feathertalk_144',gpu),net('lip_detail',gpu) if hd else None
def decode(data,mode=1):
    return cv.imdecode(np.frombuffer(data,np.uint8),mode)
def asset(name,mode=1):return decode((A/name).read_bytes(),mode)
def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)
def trim(b):
    x,y,w,h=cv.boundingRect((b[:,:,3]>64).astype('uint8'))
    if w*h==0:raise ValueError('未发现商品，请更换图片或重新框选')
    return b[y:y+h,x:x+w].copy()

def load_image(path):
    with Image.open(path) as im:
        im=ImageOps.exif_transpose(im)
        im.thumbnail((2048,2048))
        return cv.cvtColor(np.array(im.convert('RGBA')),cv.COLOR_RGBA2BGRA)
def cut(b):
    if (b[:,:,3]<60).mean()>.025:return trim(b)
    h,w=b.shape[:2]
    if h>w*1.65:b=b[:w];h=w
    model=net('u2netp')
    arr=cv.resize(b[:,:,:3],(320,320))[:,:,::-1]/255.
    arr=(arr-[.485,.456,.406])/[.229,.224,.225]
    mask=model.run(None,{model.get_inputs()[0].name:arr.transpose(2,0,1)[None].astype('f')})[0].squeeze()
    mask=smooth((mask-.16)/.67)
    if (mask>.5).mean()<.008:raise ValueError('自动抠图没有找到主体，请手动框选')
    b=b.copy();b[:,:,3]=cv.resize(mask*255,(w,h))
    return trim(b)

def read_text(b):
    det,rec=net('ocr_det'),net('ocr_rec')
    keys=['']+(A/'ocr_keys.txt').read_text('utf8').splitlines()+[' ']
    h,w=b.shape[:2];u,v=[max(32,32*round(30*d/max(w,h))) for d in (w,h)]
    def run(model,b):
        return model.run(None,{model.get_inputs()[0].name:b.transpose(2,0,1)[None].astype('f')})[0].squeeze()
    prob=run(det,(cv.resize(b[:,:,:3],(u,v))/255-[.485,.456,.406])/[.229,.224,.225])
    boxes=sorted([cv.boundingRect(c) for c in cv.findContours((prob>.32).astype('uint8'),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]],key=lambda r:(r[1],r[0]))
    lines=[]
    for x,y,ww,hh in boxes[:90]:
        if ww<9 or hh<5:continue
        pad=hh*.38
        tile=b[max(0,int((y-pad)*h/v)):int((y+hh+pad)*h/v),max(0,int((x-pad)*w/u)):int((x+ww+pad)*w/u),:3]
        out=run(rec,cv.resize(tile,(max(48,min(1152,round(48*tile.shape[1]/tile.shape[0]))),48))/127.5-1)
        ids=out.argmax(-1);mask=(ids>0)&(ids!=np.r_[-1,ids[:-1]])
        if mask.any() and out.max(-1)[mask].mean()>.58:
            text=''.join(keys[i] for i in ids[mask] if i<len(keys)).strip()
            if len(text)>1:lines.append(text)
    return '\n'.join(dict.fromkeys(lines))

def plan(name,seconds,product):
    n=min(6,1+sum(seconds>=s for s in [4,8,12,17,22]))
    if name in SINGLE:
        # Do not restart a sustained gesture at each automatic edit.
        n=max(1,int(np.ceil(seconds/9.85)))
        if product and seconds>=7.2:n=max(n,2)
    seq=MIX[name] if name in MIX else [SINGLE[name]]*6
    ids=seq[:n] if n<3 else seq[:n-1]+[seq[-1]]
    detail=min(1.76,seconds/7) if product and seconds>=7.2 else 0
    length=(seconds-detail)/n
    shots=[];t=0
    for i,a in enumerate(ids):
        if i==(n+1)//2 and detail:
            shots.append((t,t+detail,6));t+=detail
        shots.append((t,t+length,a));t+=length
    return shots

@lru_cache(18)
def offsets(a):
    out=[]
    with (A/f'action{a}.bin').open('rb') as f,(A/f'matte{a}.bin').open('rb') as m:
        for i in range(240):
            out.append((f.tell(),m.tell()))
            f.seek(struct.unpack('>I',f.read(4))[0]+20,1)
            m.seek(struct.unpack('>I',m.read(4))[0],1)
    return out

def read_frame(stream,n):
    """Read exactly one compressed image. Resume failed mounted-file reads at a known offset."""
    if not 0<n<=8*1024*1024:
        raise ValueError('无效的动作帧长度')
    pos=stream.tell()
    data=bytearray()
    chunk=32768
    retries=0
    while len(data)<n:
        try:
            block=stream.read(min(n-len(data),chunk))
        except OSError as exc:
            if exc.errno!=errno.ENOMEM or retries>=3:raise
            time.sleep(.04*(2**retries))
            retries+=1
            chunk=4096
            stream.seek(pos+len(data))
            continue
        if not block:raise EOFError('动作帧数据不完整')
        data.extend(block)
    return data

class Take:
    def __init__(self,a,room,length):
        self.a=a;self.room=room
        self.length=length
        self.start=min([0,0,0,0,0,0,0,14,12,0,10,12,34,20,12,112,76,21,69][a]/25,max(0,9.9-length))
        if not room and a in (1,3) and length<2:
            self.start=min(9.9-length, (1.48 if a==1 else .88))
        self.lip=np.fromfile(A/f'lip{a}.dat','>f4').reshape(240,42)
        self.flow=np.memmap(A/f'warp{a}.bin',np.int8,'r',shape=(239,2,80,46,2))
        self.cache={}
        self.anchor=self.get(int(self.start*24))[1].copy()
    def get(self,k):
        if k not in self.cache:
            fpos,mpos=offsets(self.a)[k]
            with (A/f'action{self.a}.bin').open('rb') as f:
                f.seek(fpos);n,*geo=struct.unpack('>6i',f.read(24));im=decode(read_frame(f,n))
            if self.room:
                with (A/f'matte{self.a}.bin').open('rb') as m:
                    m.seek(mpos);mask=decode(read_frame(m,struct.unpack('>I',m.read(4))[0]),0)
                im=np.dstack((im,cv.resize(mask,(720,1260))))
            if len(self.cache)>2:self.cache.pop(next(iter(self.cache)))
            self.cache[k]=(im,np.array(geo))
        return self.cache[k]
    def sample(self,t,*,continuous=False):
        pos=min(239.,float(24*(t+self.start)));k=min(238,int(pos));z=pos-k
        b,g=self.get(k);d,h=self.get(k+1)
        if z<.001:im=b.copy()
        elif getattr(self,'viewport',None):
            from viewport import interpolate
            im=interpolate(self,b,d,k,z)
        else:
            def warp(img,field,r):
                small=field.astype('f')*(-.25*r)
                uv=cv.resize(small,(736,1276))[8:1268,8:728]
                uv+=grid()
                return cv.remap(img,uv,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
            alpha=float(smooth(z))
            im=cv.addWeighted(warp(b,self.flow[k,0],z),1-alpha,warp(d,self.flow[k,1],1-z),alpha,0)
        box=g*(1-z)+h*z
        if continuous and getattr(self,'face_track',None) is not None:
            return im,*self.face_track.sample(k,z,box)
        if not continuous:box=np.rint(box).astype(int)
        return im,box,self.lip[k]*(1-z)+self.lip[k+1]*z

@lru_cache(1)
def grid():return np.indices((1260,720),dtype='f')[::-1].transpose(1,2,0).copy()
@lru_cache(1)
def feature_net():
    return net('feather_hubert')


class Mouth:
    def __init__(self,pcm,gpu=False,hd=True,per_take=False):
        self.blender=None
        self.pcm=pcm
        power=np.sqrt(np.mean(np.pad(pcm,(0,(-len(pcm))%160)).reshape(-1,160)**2,axis=1))
        quiet=(power<max(.00045,min(.011,power.max()*.026))).astype('f')
        self.rest=cv.GaussianBlur(cv.erode(quiet[:,None],np.ones((10,1),'uint8')),(1,13),2).ravel()
        wave=(pcm-pcm.mean())/max(pcm.std(),1e-5)
        hubert=feature_net() if per_take else net('feather_hubert')
        seq=hubert.run(None,{'waveform':wave[None]})[0].reshape(-1,1024)
        self.feat=np.pad(seq,((20,25),(0,0)))
        self.net,self.detail=networks(gpu,hd)
        self.ref=cv.resize(asset('frontal.jpg'),(152,152))[4:-4,4:-4]
        self.tint=None
        if per_take:return
        with (A/'action9.bin').open('rb') as f:
            n,_,_,w,x,y=struct.unpack('>6i',f.read(24))
            ref=decode(f.read(n));y-=round(.35*w);x-=w//2
            self.closed=cv.resize(ref[y:y+w,x:x+w],(152,152))[4:-4,4:-4].astype('f')
    def infer(self,current,t,rest=0.):
        masked=current.copy();masked[4:134,4:139]=0
        data=np.dstack((current,masked)).transpose(2,0,1)[None].astype('f')/255.
        k=int(t*50);z=t*50-k
        sound=self.feat[k:k+40]*(1-z)+self.feat[k+1:k+41]*z
        out=self.net.run(None,{'input':data,'audio':sound[None].astype('f')})[0].reshape(3,144,144).transpose(1,2,0)*255
        if rest>0 and not self.blender:
            out=out*(1-rest)+self.closed*rest
        if self.detail is not None:
            inp=np.ascontiguousarray(out.transpose(2,0,1)[None]/255,dtype='f')
            out=self.detail.run(None,{'mouth':inp})[0][0].transpose(1,2,0)*255
        return out
    def draw(self,b,geo,p,t):
        _,_,w,mx,my=geo
        x=max(0,min(b.shape[1]-w,mx-w//2));y=max(0,min(b.shape[0]-w,my-round(.35*w)))
        roi=b[y:y+w,x:x+w,:3]
        src=cv.resize(roi,(152,152))[4:-4,4:-4]
        yaw=p[40];risk=max(smooth((abs(yaw)-.115)/.18),smooth((-.084-p[11])/.044))
        rest=float(self.rest[min(len(self.rest)-1,int(t*100))])
        if self.blender:
            if rest>=.997:
                return self.blender.blend(roi,mx-x,my-y,p,risk,None,1.)
            current=self.blender.reference(src,self.ref,p,risk)
        else:current=cv.addWeighted(src,1-risk,self.ref,risk,0)
        if self.blender and hasattr(self.blender,'predict'):
            out=self.blender.predict(self,current,p,t,rest)
        else:
            out=self.infer(current,t,rest if not self.blender else 0.)
            if not self.blender:risk=max(risk,rest)
        if self.blender:
            return self.blender.blend(roi,mx-x,my-y,p,risk,out,rest)
        tilt=np.clip((p[21]-p[1])/max(.18,p[20]-p[0]),-.37,.37)
        center=np.clip(p[10]*.7,-.04,.04)
        left,right=np.clip([(center-p[0])/.192,(p[20]-center)/.192],.42,1.1)
        yy,xx=np.ogrid[:w,:w];xx=xx.astype('f');yy=yy.astype('f');xx=(xx+x-mx)/w;yy=(yy+y-my)/w
        dx=xx-risk*center
        u=71.5+152*dx/(1+risk*(np.where(dx<0,left,right)-1))
        v=np.maximum(32.8,48.7+152*(yy-risk*tilt*xx))
        if self.detail is not None:
            u=u*2+.5;v=v*2+.5
        pred=cv.remap(out,np.broadcast_to(u,(w,w)).astype('f'),v.astype('f'),cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
        ring=np.rint((p[:40].reshape(-1,2)*w)+[mx-x,my-y]).astype('i')
        mask=np.zeros((w,w),np.uint8)
        cv.fillPoly(mask,[ring],255)
        cv.ellipse(mask,(int(mx-x),int(my-y+.015*w)),(round(w*.18),round(w*.102)),0,0,360,255,-1)
        pigment=(pred[:,:,2]-pred[:,:,1]>.20*255)&(abs(xx)<.22)&(abs(yy)<.145)
        mask[pigment]=255
        r=max(2,round(w*.044));mask=cv.dilate(mask,cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,2*r+1)))
        a=cv.GaussianBlur(mask.astype('f'),(0,0),max(1,.019*w))/255.
        a*=smooth((yy-min(p[41]+.009,p[11]-.05))/.042)
        a*=smooth(np.minimum(xx-p[0]+.092-.043*smooth((-yaw-.12)/.21),p[20]-xx+.092-.043*smooth((yaw-.12)/.21))/.048)
        edge=(abs(xx)>.245)&(abs(xx)<.29)&(abs(yy)<.08)
        tint=np.clip((roi[edge]-pred[edge]).mean(0),-16,16)
        self.tint=tint if self.tint is None else self.tint*.55+tint*.45
        a=a[:,:,None]
        roi[:]=np.clip((pred+self.tint)*a+roi*(1-a),0,255)
