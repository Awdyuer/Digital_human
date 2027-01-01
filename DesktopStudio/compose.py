from engine import *
from accelerate import projector
from contact import fingers,front,shade,contact_shadow
from datetime import datetime

def audio(cfg,folder,check):
    if cfg.get('audio'): source=cfg['audio']
    else:
        req=folder.resolve()/'voice.json'
        req.write_text(json.dumps({k:cfg[k] for k in ('text','speed','zh','en')}),'utf8')
        with (folder/'log.txt').open('wb') as log:
            proc=subprocess.Popen([sys.executable,str(ROOT/'speech.py'),str(req)],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=log,stderr=log)
            try:
                if cfg.get('gpu',True) and cfg.get('_warmup'):
                    try:networks(True,cfg.get('detail',True))
                    except Exception:pass
                while proc.poll() is None:
                    check();time.sleep(.1)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        if proc.returncode:
            err=req.with_suffix('.err')
            raise ValueError(err.read_text('utf8') if err.exists() else '语音生成失败，请检查音色资源和文字')
        source=req.with_suffix('.wav')
    def ff(args):
        return subprocess.run([str(FF),'-v','error','-y',*args],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    wav=folder/'sound.wav'
    filt=['anull','highpass=f=65,lowpass=f=8900,equalizer=f=6500:t=q:w=1.5:g=-3','highpass=f=75,equalizer=f=2900:t=q:w=1.4:g=2'][cfg['tone']]
    cmd=ff(['-i',source,'-vn','-t','31','-ac','1','-ar','48000','-af',filt+',alimiter=limit=0.94:level=0:latency=1',wav])
    if cmd.returncode:raise ValueError('无法解码音频，请检查文件')
    pcm=np.frombuffer(ff(['-i',wav,'-ar','16000','-f','f32le','-']).stdout,'<f4')
    if not 16000<=len(pcm)<=480000:raise ValueError('配音需要在 1–30 秒之间，请调整文案或音频长度')
    if pcm.std()<.0001:raise ValueError('未检测到有效声音')
    return wav,pcm

@lru_cache(4)
def room(q,floor=False,background='studio'):
    if background!='studio':
        from backdrops import render
        return render(background,q,floor)
    b=asset('floor.png' if floor else 'studio.png')
    if floor:return cv.resize(b,(int(720*q),int(1280*q)))
    i=round(len(b)*.661);top=round(795*q)
    return np.vstack((cv.resize(b[:i],(int(720*q),top)),cv.resize(b[i:],(int(720*q),int(1280*q)-top))))
def paste(b,item,cx,foot,span,cap,shadow,hands=None,limit=1280,support=0,opacity=1.):
    H,W=b.shape[:2];q=W/720
    cx,foot,span,cap=[round(t*q) for t in (cx,foot,span,cap)]
    h,w=item.shape[:2];s=min(span/w,cap/h)
    w=max(2,round(w*s));h=max(2,round(h*s))
    cx=int(np.clip(cx,w//2,W-(w+1)//2));foot=int(np.clip(foot,h,H-1))
    x=cx-w//2;y=foot-h
    it=cv.resize(item,(w,h),interpolation=cv.INTER_AREA if s<1 else cv.INTER_LINEAR)
    alpha=it[:,:,3].astype('f')/255
    alpha*=opacity
    if support:contact_shadow(b,x,foot,w,support,opacity)
    if callable(shadow):shadow(b,alpha,x,foot)
    elif shadow:shade(b,alpha,x,foot)
    tile=b[y:foot,x:x+w]
    if hands:
        occ=front(tile,hands,x,y,q,limit)
        if occ is not None:
            near=cv.GaussianBlur(occ,(0,0),4*q)
            it[:,:,:3]=(it[:,:,:3]*(1-.2*near[:,:,None])).astype('uint8')
            alpha*=1-occ
    cv.blendLinear(it[:,:,:3],tile,alpha,1-alpha,dst=tile)
def width(name):
    for key,value in [('戒指|耳钉',72),('魔方|耳机|airpod|rubik|耳塞|口红',104),('牙刷|toothbrush',238),('手机|水杯|phone',165),('蒸锅|饭煲|空气炸锅|steamer',360),('椅|行李箱|chair',400),('太阳能|solar',294)]:
        if re.search(key,name,re.I):return value
    return 264

@lru_cache(64)
def label(text,sz,q=1):
    font=ImageFont.truetype(os.getenv('STUDIO_FONT') or str(Path(os.environ['WINDIR'])/'Fonts/msyhbd.ttc'),sz)
    span=round(font.getlength(text))
    if span>630*q:return label(text,max(9,int(sz*620*q/span)),q) if sz>9 else label(text[:50],10,q)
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
        self.smart=cfg.get('smart',False) and item is not None
        if self.smart:
            import direction
            from shadow import Shadow
            self.director=direction
            self.drive=direction.speech_expression(pcm) if cfg.get("expression",True) else None
            self.pauses=direction.activity(pcm)[1] if pcm is not None else np.empty(0)
            self.kind=direction.category(cfg)
            self.floor=self.kind=='floor' and SINGLE.get(cfg['mix'],0)<11
            self.span,self.cap=direction.bounds(self.kind,cfg['size'])
            item=direction.orient(item,self.kind)
            self.flat=(self.kind in ('power','shoe','brush') or item.shape[1]>1.85*item.shape[0]) and not self.floor
            self.shadow=Shadow(self.floor,self.flat)
            self.foot=direction.floor_anchor(item,self.span,self.cap) if self.floor else (987 if self.kind in ('power','shoe','brush') else 949)
            from product import Display
            self.display=Display(item,self.kind,self.span,self.cap,self.floor,self.flat,cfg.get('motion','auto'))
        elif item is not None and re.search('鞋|sneaker|shoe|牙刷|toothbrush',cfg['name'],re.I):
            h,w=item.shape[:2]
            _,(u,v),ang=cv.minAreaRect(cv.findNonZero((item[:,:,3]>120).astype('uint8')))
            if u<v:ang+=90
            ang=(ang+90)%180-90
            if 10<abs(ang)<65 and max(u,v)>1.35*min(u,v):
                box=int(np.hypot(w,h))+4
                mat=cv.getRotationMatrix2D((w/2,h/2),ang,1)
                mat[:,2]+=[(box-w)/2,(box-h)/2]
                item=trim(cv.warpAffine(item,mat,(box,box)))
        self.gpu=None;self.cfg=cfg;self.item=item;self.studio=cfg['studio'];self.previous=None
        self.background=cfg.get('background','studio') if self.studio else 'studio'
        self.lip_source=None
        self.shots=(self.director.shots(cfg,duration,self.kind,pcm) if self.smart
                    else plan(cfg['mix'],duration,item is not None))
        if self.smart:
            story=self.director.story
            voiced=self.director.activity(pcm)[0] if pcm is not None else None
            parts=story.clauses(cfg['text'],duration,voiced,cfg.get('_segments'))
            self.timeline=story.describe(self.shots,parts,cfg,self.kind)
            cfg['_timeline']=self.timeline
        self.words=captions(cfg['text']) if cfg['sub'] else []
        if self.words and self.smart and cfg.get('_segments'):
            self.words=[]
            times=[]
            for start,end,phrase,_ in parts:
                lines=captions(phrase)
                if not lines:continue
                lengths=np.cumsum([len(s)*(.36 if s.isascii() else 1)+.7 for s in lines])
                self.words.extend(lines)
                times.extend(start+(end-start)*lengths/lengths[-1])
            self.ends=np.asarray(times)
        elif self.words:
            lengths=np.cumsum([len(s)*(.36 if s.isascii() else 1)+.7 for s in self.words])
            self.ends=lengths/lengths[-1]*duration
            if pcm is not None:
                power=np.abs(np.pad(pcm,(0,(-len(pcm))%640))).reshape(-1,640).mean(1)
                active=np.cumsum(np.where(power>power.max()*.045,1.,.25))
                self.ends=np.interp(lengths/lengths[-1]*active[-1],active,np.arange(len(active))*.04)
    def on_palm(self,b,t,scale,dx,dy):
        if not (self.smart and self.take.a in (7,8) and self.kind in ('small','tiny','phone','brush')):
            return False
        if not hasattr(self,'prop'):
            from support import PalmProp
            self.prop=PalmProp(self.item,self.kind,self.span,self.cap,b.shape[1]/720)
        self.prop.draw(b,self.take,t,scale,dx,dy)
        return True

    def draw(self,t,mouth=None):
        cfg=self.cfg
        q=1.5 if cfg.get('height',1920)==1920 else 1
        W,H=int(720*q),int(1280*q)
        floor=self.floor if self.smart else bool(self.item is not None and re.search('折叠椅|露营椅|folding chair',cfg['name'],re.I))
        start,end,a=next((s for s in self.shots if t<s[1]),self.shots[-1])
        if hasattr(mouth,'mark_shot'):mouth.mark_shot(start,end,a)
        phase=(t-start)/(end-start)
        if a==6 and self.smart:
            b=self.director.soft_room(q,floor,self.flat,self.background).copy()
            index=sum(s<start and action==6 for s,_,action in self.shots)
            phrase=self.timeline[2*index+1]['phrase']
            b=self.display.detail(b,index,phase,phrase)
        elif a==6:
            b=room(q,False,self.background).copy();z=float(smooth(phase))
            paste(b,self.item,360,945,480+185*z,640+200*z,True)
        else:
            if self.previous!=start:
                self.take=Take(a,self.studio,end-start);self.previous=start
                if mouth:mouth.tint=None
                themed = self.smart and cfg['mix'] in self.director.story.THEMES
                if self.smart and (self.studio or a in self.director.NEW or themed):
                    self.director.setup(self.take,end-start,floor,start,self.pauses,cfg.get('blink',True),themed=themed)
                    self.take.steady=cfg.get("motion")=="steady"
                    shot=self.timeline[self.shots.index((start,end,a))]
                    self.director.plan_attention(self.take,shot,floor,cfg.get("expression",True) and cfg.get("gaze",True))
            if self.smart and mouth and (self.lip_source!=start or mouth.blender is None):
                from lips import LipBlend
                self.take.fps=cfg.get('fps',25)
                self.take.adaptive=cfg.get("adaptive",True)
                mouth.blender=LipBlend(self.take)
                mouth.blender.end_frame=round(end*50)
                self.lip_source=start
            precise=not self.gpu and getattr(mouth,'subpixel',False)
            if not self.gpu:
                if self.smart and self.studio:
                    import viewport
                    scale,dx,dy=self.director.camera(self.take,t-start,phase,floor)
                    self.take.viewport=viewport.window((scale,dx,dy),floor)
                im,g,p=self.take.sample(t-start,continuous=precise)
                if self.smart and getattr(self.take,'blinks',None):
                    self.director.apply_blink(im,self.take,t-start)
                if self.smart and self.drive is not None:
                    self.director.expression(im,self.take,t-start,self.drive,t)
                if self.smart:self.director.glance(im,self.take,t-start)
            elif not self.studio:
                raw,g,p=self.gpu.project(self.take,t-start,q,0,0,W,int(1260*q))
                im=cv.cvtColor(raw,cv.COLOR_BGRA2BGR)
            # Draw the mouth in the final pixel grid, after camera projection.
            if mouth and not self.studio:
                if not self.gpu:im=cv.resize(im,(W,int(1260*q)),interpolation=cv.INTER_CUBIC)
                mouth.draw(im,g*q if precise else np.rint(g*q).astype(int),p,t)
            _,_,w,mx,my=self.take.anchor
            if self.studio:
                if self.smart and self.gpu:scale,dx,dy=self.director.camera(self.take,t-start,phase,floor)
                if not self.smart:
                    scale=np.clip(168/w,1.02,1.92)*(1+.028*smooth(phase))
                    dx=360-mx*scale;dy=max(795-992*scale,min(10,383-my*scale))
                    if w>180:dy=max(dy,82-(my-1.55*w)*scale)
                    if a==14:scale=1.0;dx=360-mx;dy=-65
                    dy=max(dy,45-(my-1.68*w)*scale)
                    if floor:
                        scale=min(.75,127/w);dx=505-mx*scale;dy=934-1260*scale if a<11 else 350-my*scale
                horizon=round((935 if floor else 795)*q)
                if self.smart and not self.gpu:
                    self.director.grounding.protect(im,self.take,g,fingers(self.take,t-start,1,0,0))
                    if floor:
                        horizon=round((self.director.grounding.STAND+24)*q)
                        self.director.grounding.recover(im,self.take)
                if self.gpu:layer,g,p=self.gpu.project(self.take,t-start,scale*q,dx*q,dy*q,W,horizon,room(q,floor,self.background))
                elif self.smart:layer,area=viewport.project(im,scale*q,dx*q,dy*q,W,horizon)
                else:layer=cv.warpAffine(im,np.float32([[scale,0,dx],[0,scale,dy]])*q,(W,horizon),flags=cv.INTER_CUBIC)
                if mouth:
                    geo=(g*scale+np.array([dx,dy,0,dx,dy]))*q
                    mouth.draw(layer,geo if precise else np.rint(geo).astype(int),p,t)
                b=room(q,floor,self.background).copy()
                if self.gpu:cv.cvtColor(layer,cv.COLOR_BGRA2BGR,dst=b[:horizon])
                elif self.smart:
                    if floor:self.director.grounding.cast(b,layer,q)
                    viewport.composite(b,layer,area,floor)
                else:
                    alpha=layer[:,:,3].astype('f')/255
                    cv.blendLinear(cv.cvtColor(layer,cv.COLOR_BGRA2BGR),b[:horizon],alpha,1-alpha,dst=b[:horizon])
                if self.item is not None:
                    s=cfg['size']/100
                    if self.smart and floor:self.display.draw(b,524 if a==8 else 196,self.foot,self.shadow)
                    elif self.smart:
                        hands=fingers(self.take,t-start,scale,dx,dy)
                        if not self.on_palm(b,t-start,scale,dx,dy):
                            center={7:218,8:502}.get(a,360)
                            self.display.draw(b,center,self.foot,self.shadow,hands)
                    elif floor:paste(b,self.item,196,963,min(370,326*s),min(540,470*s),True)
                    else:paste(b,self.item,360,920,min(545,width(cfg['name'])*s),min(404,375*s),True,fingers(self.take,t-start,scale,dx,dy),795)
            else:
                if not mouth and not self.gpu:im=cv.resize(im,(W,int(1260*q)),interpolation=cv.INTER_CUBIC)
                b=cv.copyMakeBorder(im,0,H-len(im),0,0,cv.BORDER_REPLICATE)
                if self.item is not None:
                    s=cfg['size']/100
                    hands=fingers(self.take,t-start,1,0,0)
                    span=min(350,self.span*.75 if self.smart else width(cfg['name'])*.75*s)
                    cap=min(360,self.cap*.75 if self.smart else 215*s)
                    if self.on_palm(b,t-start,1,0,0):
                        pass
                    elif self.smart and a in self.director.NEW:
                        center={7:159,8:561,9:574,10:570}[a]
                        if floor:
                            paste(b,self.item,center,1195,min(span,250),self.cap*.75,self.shadow,hands)
                        else:
                            paste(b,self.item,center,905 if a in (9,10) else 764,min(span,250),cap,False,hands)
                    elif a in (1,3):
                        # Open hands only. Small props use one palm to avoid hanging in the gap.
                        pos=(t-start+self.take.start)*24
                        opacity=smooth((pos-(26 if a==1 else 12))/7)*smooth(((238 if a==1 else 213)-pos)/8)
                        track=np.fromfile(A/f'track{a}.bin','>i2').reshape(-1,2)
                        cx,foot=track[min(len(track)-1,round(pos*25/24))]*5/3
                        if hands:
                            palm=min(hands,key=lambda h:h[9,0])
                            if a==3 and min(span,cap*self.item.shape[1]/self.item.shape[0])>150:
                                cx,foot=np.mean([h[9] for h in hands],axis=0) if len(hands)==2 else (360,foot)
                            elif palm[9,0]<360:cx,foot=palm[[5,9,13,17]].mean(0)
                        if opacity>0:paste(b,self.item,cx,foot+1,span,cap,False,hands,support=a,opacity=opacity)
                    elif a==14:
                        paste(b,self.item,441,1196,span,cap,self.shadow if self.smart else True,hands)
                    else:
                        if a in (15,16,17,18):cx,foot=360,820
                        else:cx,foot=(150 if a==7 else 567),575 if a<11 else 740
                        paste(b,self.item,cx,foot,span,cap,False,hands)
        if self.item is not None and cfg['name']:
            badge=label(cfg['name'][:30],int(24*q),q)
            paste(b,badge,28+badge.shape[1]/(2*q),98,badge.shape[1]/q,badge.shape[0]/q,False)
        if self.words:
            line=self.words[min(len(self.words)-1,self.ends.searchsorted(t))]
            title=label(line,round(33*q),q)
            paste(b,title,360,1185 if self.smart and floor else 1095,title.shape[1]/q,title.shape[0]/q,False)
        return b

@lru_cache(2)
def nvenc(res):
    probe=[str(FF),'-v','error','-f','lavfi','-i','color=s='+res+':r=50','-frames:v','2','-c:v','h264_nvenc','-f','null','-']
    return subprocess.run(probe,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),capture_output=True).returncode==0

def _export(cfg,item,progress,check,preview=False):
    out=Path(cfg['out']);out.mkdir(exist_ok=True,parents=True)
    safe=re.sub(r'[^\w-]','',cfg['name'])[:22] or '口播'
    target=out/('带货精灵_'+safe+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+('.wav' if preview else '.mp4'))
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder=Path(tmp);progress(1,'准备配音')
        wav,pcm=audio(dict(cfg,_warmup=not preview),folder,check);check()
        if preview:wav.rename(target);return target
        progress(5,'分析发音与镜头')
        fps=cfg['fps'];duration=len(pcm)/16000;count=(len(pcm)*fps+15999)//16000
        scene=Scene(cfg,item,duration,pcm)
        gpu=cfg.get('gpu',True)
        res='1080x1920' if cfg.get('height',1920)==1920 else '720x1280'
        hw=gpu and nvenc(res)
        if scene.smart and not gpu and (ROOT/'natural.py').is_file():
            from natural import NaturalMouth
            mouth=NaturalMouth(pcm,cfg)
        else:
            mouth=Mouth(pcm,gpu,cfg.get('detail',True),per_take=scene.smart)
        dml=gpu and 'DmlExecutionProvider' in mouth.net.get_providers()
        path=('DirectML' if dml else 'CPU')+' / '+('NVENC' if hw else 'x264')
        if gpu:scene.gpu=projector()
        if scene.gpu:path+=' / OpenCL'
        cfg['backend']=path
        # Keep the normal quality, but permit a faster local iteration pass
        # through STUDIO_X264_PRESET. This only changes encoding speed.
        x264_preset=os.getenv('STUDIO_X264_PRESET','veryfast')
        codec=['h264_nvenc','-preset','p5','-rc','vbr','-cq','17','-b:v','0'] if hw else ['libx264','-preset',x264_preset,'-crf','17']
        movie=folder/'output.mp4'
        command=[str(FF),'-v','error','-f','rawvideo','-pix_fmt','yuv420p' if res=='1080x1920' else 'bgr24','-s',res,'-r',str(fps),'-i','pipe:0','-i',str(wav),'-c:v',*codec,'-pix_fmt','yuv420p','-threads',os.getenv('STUDIO_THREADS','4'),'-c:a','aac','-b:a','160k','-movflags','+faststart',str(movie)]
        with (folder/'encode.log').open('wb') as log:
            proc=subprocess.Popen(command,stdin=subprocess.PIPE,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                for i in range(count):
                    check();b=scene.draw(i/fps,mouth)
                    if b.shape[1]==1080:
                        buf=cv.cvtColor(b,cv.COLOR_BGR2YUV_I420)
                        proc.stdin.write(buf.data)
                    else:proc.stdin.write(b.data)
                    if i%4==0:
                        preview_frame=None if scene.smart else cv.resize(b,(360,640))
                        progress(6+int(92*i/count),f'{path}   {i+1} / {count}',preview_frame)
                proc.stdin.close()
                if proc.wait():raise ValueError('视频编码失败，请检查剩余磁盘空间')
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                proc.stdin.close()
        check();movie.rename(target);return target

def export(cfg,item,progress,check,preview=False):
    try:return _export(cfg,item,progress,check,preview)
    except (InterruptedError,ValueError,FileNotFoundError,PermissionError):raise
    except Exception:
        if preview or not cfg.get('gpu',True):raise
        check();progress(0,'加速不可用，正在切换到 CPU')
        cpu=dict(cfg,gpu=False)
        result=_export(cpu,item,progress,check)
        cfg['backend']=cpu['backend']
        return result
