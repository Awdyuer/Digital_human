from engine import *
from datetime import datetime

def audio(cfg,folder,check):
    if cfg.get('audio'): source=cfg['audio']
    else:
        req=folder/'voice.json'
        req.write_text(json.dumps({k:cfg[k] for k in ('text','speed','zh','en')}),'utf8')
        with (folder/'log.txt').open('wb') as log:
            proc=subprocess.Popen([sys.executable,str(ROOT/'speech.py'),str(req)],creationflags=0x08000000,stdout=log,stderr=log)
            try:
                while proc.poll() is None:
                    check();time.sleep(.1)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        if proc.returncode:
            err=req.with_suffix('.err')
            raise ValueError(err.read_text('utf8') if err.exists() else '语音生成失败，请检查音色资源和文字')
        source=req.with_suffix('.wav')
    def ff(args):
        return subprocess.run([str(FF),'-v','error','-y',*args],capture_output=True,creationflags=0x08000000)
    wav=folder/'sound.wav'
    filt=['anull','highpass=f=65,lowpass=f=8900,equalizer=f=6500:t=q:w=1.5:g=-3','highpass=f=75,equalizer=f=2900:t=q:w=1.4:g=2'][cfg['tone']]
    cmd=ff(['-i',source,'-vn','-t','31','-ac','1','-ar','48000','-af',filt+',alimiter=limit=0.94:level=0:latency=1',wav])
    if cmd.returncode:raise ValueError('无法解码音频，请检查文件')
    pcm=np.frombuffer(ff(['-i',wav,'-ar','16000','-f','f32le','-']).stdout,'<f4')
    if not 16000<=len(pcm)<=480000:raise ValueError('配音需要在 1–30 秒之间，请调整文案或音频长度')
    if pcm.std()<.0001:raise ValueError('未检测到有效声音')
    return wav,pcm

@lru_cache(1)
def room():
    b=asset('studio.png');i=round(len(b)*.661)
    return np.vstack((cv.resize(b[:i],(720,795)),cv.resize(b[i:],(720,465))))
def paste(b,item,cx,foot,span,cap,shadow):
    h,w=item.shape[:2];s=min(span/w,cap/h)
    w=max(2,round(w*s));h=max(2,round(h*s))
    cx=int(np.clip(cx,w//2,720-(w+1)//2));foot=int(np.clip(foot,h,1259))
    x=cx-w//2;y=foot-h
    if shadow:
        for r,v in [(w*.53,.15),(w*.33,.24)]:
            sl=b[foot-40:min(1260,foot+40)]
            g=cv.getGaussianKernel(720,max(2,r*.62)).ravel()
            xx=np.roll(g,cx-360);yy=cv.getGaussianKernel(80,max(3,r*.047))[:len(sl)]
            sh=yy*xx;sl[:]=sl*(1-v*sh/sh.max())[:,:,None]
    it=cv.resize(item,(w,h),interpolation=cv.INTER_AREA if s<1 else cv.INTER_LINEAR)
    alpha=it[:,:,3:]/255.
    tile=b[y:foot,x:x+w];tile[:]=tile*(1-alpha)+it[:,:,:3]*alpha
def width(name):
    for key,value in [('戒指|耳钉',72),('魔方|耳机|airpod|rubik|耳塞|口红',104),('牙刷|手机|水杯|phone',165),('蒸锅|饭煲|空气炸锅|steamer',360),('椅|行李箱|chair',400),('太阳能|solar',294)]:
        if re.search(key,name,re.I):return value
    return 264

@lru_cache(64)
def label(text,sz):
    font=ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts/msyhbd.ttc'),sz)
    span=round(font.getlength(text))
    if span>630:return label(text,max(9,int(sz*620/span))) if sz>9 else label(text[:50],10)
    img=Image.new('RGBA',(span+42,sz+32))
    draw=ImageDraw.Draw(img);draw.rounded_rectangle((0,0,img.width-1,img.height-1),radius=18,fill=(10,48,48,228))
    draw.text((img.width/2,img.height/2-2),text,anchor='mm',font=font,fill='white')
    return cv.cvtColor(np.asarray(img),cv.COLOR_RGBA2BGRA)
def captions(text):
    chunks=[]
    for line in re.split('[，,。？！；!?;\n]+',text):
        line=line.strip()
        while line:
            limit=33 if line.isascii() else 14
            n=max(line.rfind(' ',0,limit),0) if len(line)>limit and line.isascii() else 0
            chunks.append(line[:n or limit]);line=line[n or limit:].strip()
    return chunks

class Scene:
    def __init__(self,cfg,item,duration,pcm=None):
        if item is not None and re.search('鞋|sneaker|shoe',cfg['name'],re.I):
            h,w=item.shape[:2]
            _,(u,v),ang=cv.minAreaRect(cv.findNonZero((item[:,:,3]>120).astype('uint8')))
            if u<v:ang+=90
            ang=(ang+90)%180-90
            if 10<abs(ang)<65 and max(u,v)>1.35*min(u,v):
                box=int(np.hypot(w,h))+4
                mat=cv.getRotationMatrix2D((w/2,h/2),ang,1)
                mat[:,2]+=[(box-w)/2,(box-h)/2]
                item=trim(cv.warpAffine(item,mat,(box,box)))
        self.cfg=cfg;self.item=item;self.studio=cfg['studio'];self.previous=None
        self.shots=plan(cfg['mix'],duration,item is not None)
        self.words=captions(cfg['text']) if cfg['sub'] else []
        if self.words:
            lengths=np.cumsum([len(s)*(.36 if s.isascii() else 1)+.7 for s in self.words])
            self.ends=lengths/lengths[-1]*duration
            if pcm is not None:
                power=np.abs(np.pad(pcm,(0,(-len(pcm))%640))).reshape(-1,640).mean(1)
                active=np.cumsum(np.where(power>power.max()*.045,1.,.25))
                self.ends=np.interp(lengths/lengths[-1]*active[-1],active,np.arange(len(active))*.04)
    def draw(self,t,mouth=None):
        cfg=self.cfg
        start,end,a=next((s for s in self.shots if t<s[1]),self.shots[-1])
        phase=(t-start)/(end-start)
        if a==6:
            b=room().copy();z=float(smooth(phase))
            paste(b,self.item,360,945,480+185*z,640+200*z,True)
        else:
            if self.previous!=start:
                self.take=Take(a,self.studio,end-start);self.previous=start
                if mouth:mouth.tint=None
            im,g,p=self.take.sample(t-start)
            if mouth:mouth.draw(im,g,p,t)
            _,_,w,mx,my=self.take.anchor
            if self.studio:
                scale=np.clip(168/w,1.02,1.92)*(1+.028*smooth(phase))
                dx=360-mx*scale;dy=max(795-992*scale,min(10,383-my*scale))
                if w>180:dy=max(dy,82-(my-1.55*w)*scale)
                if a==14:scale=1.0;dx=360-mx;dy=-65
                dy=max(dy,45-(my-1.68*w)*scale)
                layer=cv.warpAffine(im,np.float32([[scale,0,dx],[0,scale,dy]]),(720,795))
                b=room().copy()
                alpha=layer[:,:,3]
                b[:795]=cv.blendLinear(layer[:,:,:3],b[:795],alpha.astype('f')/255,1-alpha.astype('f')/255)
                if self.item is not None:
                    s=cfg['size']/100
                    paste(b,self.item,360,920,min(545,width(cfg['name'])*s),min(404,375*s),True)
            else:
                b=im
                if self.item is not None:
                    s=cfg['size']/100
                    if a in (1,3):
                        tracks=np.fromfile(A/f'track{a}.bin','>i2').reshape(-1,2)
                        cx,foot=map(int,tracks[min(249,int((t-start)*25))]*5/3)
                        foot+=9
                    elif a in (14,15,16,17,18):cx,foot=360,820 if a>=11 else 553
                    else:cx,foot=(150 if a in (1,7) else 567),575 if a<11 else 740
                    paste(b,self.item,cx,foot,min(350,width(cfg['name'])*.75*s),min(360,215*s),False)
        if self.item is not None and cfg['name']:
            badge=label(cfg['name'][:30],24)
            paste(b,badge,28+badge.shape[1]//2,98,badge.shape[1],badge.shape[0],False)
        if self.words:
            line=self.words[min(len(self.words)-1,self.ends.searchsorted(t))]
            title=label(line,33);paste(b,title,360,1095,title.shape[1],title.shape[0],False)
        return cv.copyMakeBorder(b,0,20,0,0,cv.BORDER_REPLICATE)

def export(cfg,item,progress,check,preview=False):
    out=Path(cfg['out']);out.mkdir(exist_ok=True,parents=True)
    target=out/('带货精灵_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+('.wav' if preview else '.mp4'))
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder=Path(tmp);progress(1,'准备配音')
        wav,pcm=audio(cfg,folder,check);check()
        if preview:wav.rename(target);return target
        progress(5,'分析发音与镜头')
        fps=cfg['fps'];duration=len(pcm)/16000;count=int(np.ceil(duration*fps))
        scene=Scene(cfg,item,duration,pcm);mouth=Mouth(pcm)
        movie=folder/'output.mp4'
        command=[str(FF),'-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','720x1280','-r',str(fps),'-i','pipe:0','-i',str(wav),'-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-threads','4','-c:a','aac','-b:a','160k','-movflags','+faststart',str(movie)]
        with (folder/'encode.log').open('wb') as log:
            proc=subprocess.Popen(command,stdin=subprocess.PIPE,stderr=log,creationflags=0x08000000)
            try:
                for i in range(count):
                    check();b=scene.draw(i/fps,mouth)
                    proc.stdin.write(b.data)
                    if i%4==0:progress(6+int(92*i/count),f'合成 {i+1} / {count}',b)
                proc.stdin.close()
                if proc.wait():raise ValueError('视频编码失败，请检查剩余磁盘空间')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                proc.stdin.close()
        check();movie.rename(target);return target
