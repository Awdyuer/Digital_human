"""Single-worker CPU studio. Run one Uvicorn process per data directory."""
import base64
import json
import logging
import os
import secrets
import re
import tempfile
import shutil
import wave
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

os.environ.setdefault("STUDIO_THREADS","4")
ROOT = Path(__file__).resolve().parent
if sys.platform == "win32":
    os.environ.setdefault("STUDIO_FFMPEG",str(ROOT.parent/"WindowsV031/app/ffmpeg.exe"))
from fastapi import FastAPI, HTTPException, Request, UploadFile, Form, Query
from fastapi.responses import FileResponse, Response
from PIL import Image
from pydantic import BaseModel, Field, ValidationError
from compose import Scene, audio, export, load_image, MIX, SINGLE, cv
from direction import CATEGORIES, LABELS, category, mix_groups
from isolation import isolate
import story
import prosody
import studio_store as store
from writing import draft, STYLES, VARIANTS
from backdrops import BACKGROUNDS, thumbnail
import cloud

cv.ocl.setUseOpenCL(False)
DATA = store.DATA
PASSWORD = os.getenv("STUDIO_PASSWORD","")
PRESETS = {"fast":(1280,25,False),"standard":(1920,25,True),"high":(1920,50,True)}
EXAMPLES = dict(zip(["shoe","earbuds","chair","solar","brush"],["红色运动鞋","蓝牙耳机","折叠椅","太阳能灯","牙刷"]))
stop = threading.Event()

class Settings(BaseModel):
    name: str = Field(min_length=1,max_length=60)
    text: str = Field(min_length=1,max_length=600)
    preset: Literal["fast","standard","high"]="fast"
    mix: str="小羽新版组合"
    blink: bool=True
    expression: bool=True
    studio: bool=True
    background: str='studio'
    draft_style: int=Field(0,ge=0,lt=len(STYLES))
    auto: bool=True
    sub: bool=True
    size: int=Field(100,ge=50,le=160)
    category: str="auto"
    speed: float=Field(1.3,ge=.8,le=1.6)
    # 18 seconds is the normal delivery length. Set 0 for the original audio duration.
    target_seconds: Literal[0,18]=18
    zh: Literal[11,17]=17
    en: Literal[0,1]=0
    tone: Literal[0,1,2]=1

    subject:int=Field(0,ge=0,le=4)
    crop:tuple[float,float,float,float]|None=None
    motion:Literal['auto','steady','macro']='auto'
    follow:bool=True
    gaze:bool=True
    adaptive:bool=True
    lip_quality:Literal['auto','natural','light']='auto'
    delivery:Literal['natural','warm','energetic','clear','original']='natural'
    emphasis:str=Field('',max_length=100)


class Speaker:
    """One warm TTS process per server. A cancelled render does not kill an
    unrelated preview or shut down the video worker."""
    def __init__(self):
        self.proc=None
        self.lock=threading.Lock()

    def close(self):
        proc,self.proc=self.proc,None
        if not proc:return
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=2)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        proc.stdin.close()
        proc.stdout.close()

    def render(self,settings,path,check=lambda:None,preview=False):
        if preview:
            if not self.lock.acquire(blocking=False):raise HTTPException(429,'配音正忙，请稍后试听')
        else:
            while not self.lock.acquire(timeout=.15):check()
        try:
            check()
            if self.proc is None or self.proc.poll() is not None:
                self.close()
                self.proc=subprocess.Popen([sys.executable,str(ROOT/"speaker.py")],stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE,text=True,encoding="utf8",
                                           creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.proc.stdin.write(json.dumps([settings,str(path)])+"\n")
            self.proc.stdin.flush()
            result=[]
            def receive(pipe):
                try:result.append(pipe.readline())
                except (OSError,ValueError):result.append("")
            reader=threading.Thread(target=receive,args=(self.proc.stdout,),daemon=True)
            reader.start()
            started=time.monotonic()
            while reader.is_alive():
                check()
                if time.monotonic()-started>180:raise ValueError("配音超时，请精简文案")
                reader.join(.12)
            if not result[0]:raise ValueError("配音进程退出，请检查资源与内存")
            response=json.loads(result[0])
            if isinstance(response,str):raise ValueError(response)
            return response.get('segments',[])
        except (InterruptedError,store.Cancelled,ValueError,OSError):
            self.close()
            raise
        finally:
            self.lock.release()


speaker=Speaker()

def normalize_voice(path, settings):
    """Fit a normal-length voice to the requested delivery length without
    slowing a short script into unnatural syllables. Mouth analysis consumes
    this same file, so video and phoneme timing remain identical."""
    target=int(settings.get('target_seconds') or 0)
    if target not in (0,18):
        raise ValueError('时长只能选择原始时长或 18 秒')
    if not target:
        return None
    try:
        with wave.open(str(path),'rb') as stream:
            duration=stream.getnframes()/max(1,stream.getframerate())
    except (OSError,wave.Error):
        return None
    # A short script needs more copy. Do not create an obviously slow voice.
    if duration < 12.0 or abs(duration-target) < .18:
        return round(duration,3)
    ratio=duration/target
    factors=[]
    while ratio>2.0:
        factors.append(2.0); ratio/=2.0
    while ratio<.5:
        factors.append(.5); ratio/=.5
    factors.append(ratio)
    ff=os.getenv('STUDIO_FFMPEG') or shutil.which('ffmpeg')
    if not ff:
        raise ValueError('18 秒配音需要 ffmpeg')
    temp=path.with_name(path.stem+'.target.wav')
    filt=','.join(f'atempo={x:.8f}' for x in factors)
    proc=subprocess.run([ff,'-v','error','-y','-i',str(path),'-af',filt,str(temp)],
                        capture_output=True)
    if proc.returncode or not temp.is_file():
        temp.unlink(missing_ok=True)
        raise ValueError('无法将配音调整到 18 秒')
    os.replace(temp,path)
    return target


def rescale_segments(segments, old_duration, new_duration):
    """Move TTS segment boundaries with the audio after time-stretching."""
    if not segments or old_duration <= 0 or new_duration <= 0:
        return segments
    scale = new_duration / old_duration
    if abs(scale - 1.0) < 1e-6:
        return segments
    adjusted=[]
    for segment in segments:
        if len(segment) < 3:
            adjusted.append(segment)
            continue
        start,end = float(segment[0])*scale, float(segment[1])*scale
        item=[round(start,5),round(end,5),*segment[2:]]
        adjusted.append(item)
    return adjusted

wake=threading.Event()


def render(job,cancel):
    key=job["id"]
    root=store.folder(key)
    settings=Settings.model_validate_json(job["settings"]).model_dump()
    height,fps,hd=PRESETS[settings["preset"]]
    start=time.monotonic()
    def check():
        if cancel.is_set():raise store.Cancelled()
        if stop.is_set():raise InterruptedError()
    def progress(n,message,*_):
        check()
        store.progress(key,8+int(n*.91),message)
    store.progress(key,1,"分离商品主体")
    image,report=isolate(load_image(root/"input"),settings,check)
    check()
    store.progress(key,4,"生成双语配音")
    # Everything except the original input and the atomically published
    # movie lives in one disposable per-attempt directory.
    with tempfile.TemporaryDirectory(prefix="attempt-",dir=root) as tmp:
        audio=Path(tmp)/"voice.wav"
        segments=speaker.render(settings,audio,check)
        with wave.open(str(audio),'rb') as stream:
            original_duration=stream.getnframes()/max(1,stream.getframerate())
        actual_duration=normalize_voice(audio,settings)
        if actual_duration is not None and original_duration >= 12.0:
            segments=rescale_segments(segments,original_duration,actual_duration)
        if actual_duration is not None: settings["voice_duration"]=actual_duration
        check()
        cfg=dict(settings,height=height,fps=fps,detail=hd,gpu=False,smart=True,
                 audio=str(audio),out=tmp,_segments=segments if settings['delivery']!='original' else [],
                 _mouth_segments=segments)
        movie=export(cfg,image,progress,check)
        check()
        report=dict(isolation=report,timeline=cfg['_timeline'],height=height,fps=fps,mouth=cfg.get('_mouth'),
                    category=category(settings),delivery=settings['delivery'],backend=cfg.get('backend'),
                    background=settings['background'] if settings['studio'] else 'source')
        store.finish(key,time.monotonic()-start,'done','已完成',movie,report)


def worker():
    while not stop.is_set():
        wake.clear()
        job,event=store.claim()
        if not job:
            wake.wait(.8)
            continue
        start=time.monotonic()
        try:
            render(job,event)
        except store.Cancelled:
            store.finish(job['id'],time.monotonic()-start,'cancelled','已取消')
        except InterruptedError:
            store.finish(job['id'],0,'queued','等待恢复')
        except Exception as exc:
            logging.exception("Job %s failed",job["id"])
            store.finish(job['id'],time.monotonic()-start,'failed',
                         str(exc)[:240] if isinstance(exc,ValueError) else '生成失败，请检查素材和本机资源')


@asynccontextmanager
async def lifespan(app):
    stop.clear()
    store.initialize()
    thread=threading.Thread(target=worker,daemon=True)
    thread.start()
    try:yield
    finally:
        stop.set()
        wake.set()
        thread.join(10)
        with speaker.lock:speaker.close()


app=FastAPI(title="带货精灵 CPU",version="2.0",lifespan=lifespan)

@app.middleware("http")
async def access(request:Request,call_next):
    if PASSWORD:
        token=base64.b64encode(("studio:"+PASSWORD).encode()).decode()
        if not secrets.compare_digest(request.headers.get("authorization","").encode(),("Basic "+token).encode()):
            return Response(status_code=401,headers={"WWW-Authenticate":'Basic realm="Studio"'})
    if request.method=="POST" and request.headers.get("origin"):
        if urlsplit(request.headers["origin"]).netloc!=request.headers.get("host"):
            return Response(status_code=403)
    length=request.headers.get("content-length","0")
    if not length.isdecimal() or len(length)>12 or int(length)>13*1024*1024:
        return Response("图片过大",status_code=413)
    return await call_next(request)

@app.get("/")
def home():
    return FileResponse(ROOT/"index.html",headers={'Cache-Control':'no-cache'})


@app.get('/studio.css')
def styles():
    return FileResponse(ROOT/'studio.css',media_type='text/css',headers={'Cache-Control':'no-cache'})


@app.get('/studio.js')
def scripts():
    return FileResponse(ROOT/'studio.js',media_type='text/javascript',headers={'Cache-Control':'no-cache'})

@app.get("/api/options")
def options():
    return dict(version=app.version,categories=CATEGORIES,mixes=list(MIX)+list(SINGLE),styles=STYLES,examples=EXAMPLES,
                face_fit=dict(landmarks=40,vertices=32,provider='CPUExecutionProvider'),
                draft_variants=VARIANTS,backgrounds={**BACKGROUNDS,'source':'原背景'},
                mix_groups=mix_groups(),mix_hints={k:v.hint + (' 落地商品改用全身动作。' if v.floor else '')
                                                for k,v in story.THEMES.items()},
                motions=story.MODES,deliveries=prosody.STYLES,labels=LABELS,default_mix=Settings.model_fields['mix'].default,
                durations=[0,18],default_duration=Settings.model_fields['target_seconds'].default,default_speed=Settings.model_fields['speed'].default,
                deepseek=bool(PASSWORD and os.getenv("DEEPSEEK_API_KEY")))

@app.get("/api/backgrounds/{code}")
def backdrop(code:str):
    if code not in BACKGROUNDS and code!='source':
        raise HTTPException(404)
    return Response(thumbnail(code),media_type='image/jpeg',headers={'Cache-Control':'private, max-age=86400'})

@app.get("/examples/{name}")
def example(name:str):
    if name not in EXAMPLES:
        raise HTTPException(404)
    return FileResponse(ROOT/"examples"/(name+".png"))

class Copy(BaseModel):
    name:str=Field(min_length=1,max_length=60)
    points:str=Field("",max_length=240)
    group:str=Field("",max_length=80)
    style:int=Field(0,ge=0,lt=len(STYLES))
    variant:int=Field(0,ge=0,lt=VARIANTS)
    choices:bool=False
    online:bool=False

@app.post("/api/draft")
def write(data:Copy):
    if not data.online:
        def generate(i):
            return draft(data.name,data.points,data.group,data.style,i)
        if data.choices:
            variants=[generate(i) for i in range(VARIANTS)]
            return {"text":variants[data.variant],"choices":variants}
        return {"text":generate(data.variant)}
    key=os.getenv("DEEPSEEK_API_KEY")
    if not key or not PASSWORD:
        raise HTTPException(400,"请在服务器配置访问密码与 DeepSeek 密钥")
    prompt="仅写一段约60字中文商品推荐口播，不虚构功效或价格。"+json.dumps(
        [data.name,data.points,data.group,STYLES[data.style]],ensure_ascii=False)
    try:
        return {"text":cloud.request(key,os.getenv("DEEPSEEK_MODEL","deepseek-flash"),prompt)}
    except Exception:
        raise HTTPException(502,"写稿失败，请检查模型、密钥或网络")

def validate_settings(cfg):
    if cfg.background not in BACKGROUNDS:
        raise HTTPException(422,'请重新选择视频背景')
    if cfg.mix not in MIX and cfg.mix not in SINGLE or not cfg.name.strip():
        raise HTTPException(422,"请填写品名、文案并选择有效动作")
    if cfg.category not in CATEGORIES:
        raise HTTPException(422,"请重新选择商品类别")
    if not cfg.text.strip():raise HTTPException(422,'请填写口播稿')
    if cfg.crop:
        x,y,r,b=cfg.crop
        if not (0<=x<r<=1 and 0<=y<b<=1):raise HTTPException(422,'请重新框选商品区域')


def validate(image, settings):
    try:
        cfg=Settings.model_validate_json(settings)
    except ValidationError:
        raise HTTPException(422,"请检查商品名、文案和参数")
    validate_settings(cfg)
    if image.size and image.size>12*1024*1024:
        raise HTTPException(413,"商品图超过 12 MB")
    try:
        with Image.open(image.file,formats=["PNG","JPEG","WEBP"]) as im:
            if min(im.size)<12 or im.width*im.height>16000000:
                raise ValueError()
            im.verify()
    except Exception:
        raise HTTPException(422,"请上传 1600 万像素以内的 PNG、JPEG 或 WebP")
    image.file.seek(0)
    return cfg

preview_lock=threading.Lock()


def header(value):
    return json.dumps(value,ensure_ascii=True,separators=(',',':'))


@app.post("/api/isolate")
def isolate_view(image:UploadFile,settings:str=Form()):
    cfg=validate(image,settings)
    if not preview_lock.acquire(blocking=False):raise HTTPException(429,"正在处理另一张图片")
    try:
        item,info=isolate(load_image(image.file),cfg.model_dump())
        # Never export an invisible copy of adjacent promotional content.
        item[item[:,:,3]==0,:3]=0
        return Response(cv.imencode(".png",item)[1].tobytes(),media_type="image/png",
                        headers={"X-Isolation":header(info),"Cache-Control":"no-store"})
    except ValueError as exc:raise HTTPException(422,str(exc))
    finally:preview_lock.release()


@app.post("/api/preview")
def preview(image:UploadFile,settings:str=Form(),shot:int=Form(0,ge=0,le=12),
            duration:float=Form(0,ge=0,le=30)):
    cfg=validate(image,settings)
    if not preview_lock.acquire(blocking=False):
        raise HTTPException(429,"预览正在生成，请稍后重试")
    try:
        settings=cfg.model_dump()
        item,info=isolate(load_image(image.file),settings)
        if not duration:
            length=sum(.34 if c.isascii() else 1. for c in cfg.text)
            duration=min(30,max(1.,length/(3.85*cfg.speed)))
        _,fps,_=PRESETS[cfg.preset]
        scene=Scene(dict(settings,height=1280,fps=fps,gpu=False,smart=True),item,duration)
        shot=min(shot,len(scene.shots)-1)
        begin,end,_=scene.shots[shot]
        frame=scene.draw(begin+.54*(end-begin))
        return Response(cv.imencode(".jpg",cv.resize(frame,(540,960),interpolation=cv.INTER_AREA))[1].tobytes(),
                        media_type="image/jpeg",headers={"X-Product-Category":scene.kind,
                        "X-Isolation":header(info),"X-Timeline":header(scene.timeline),"Cache-Control":"no-store"})
    except ValueError as exc:raise HTTPException(422,str(exc))
    finally:preview_lock.release()


@app.post('/api/voice')
def listen(data:Settings):
    validate_settings(data)
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        path=Path(tmp)/'demo.wav'
        try:
            settings=data.model_dump()
            speaker.render(settings,path,preview=True)
            normalize_voice(path,settings)
            cfg=dict(settings,audio=str(path))
            wav,pcm=audio(cfg,Path(tmp),lambda:None)
            return Response(wav.read_bytes(),media_type='audio/wav',
                            headers={'X-Duration':str(round(len(pcm)/16000,4)),'Cache-Control':'no-store'})
        except ValueError as exc:raise HTTPException(422,str(exc))


@app.post("/api/jobs",status_code=202)
def submit(image:UploadFile,settings:str=Form()):
    cfg=validate(image,settings)
    result=store.enqueue(image,cfg)
    wake.set()
    return result


@app.get("/api/jobs")
def jobs(offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500)):
    return store.listing(offset,limit)


@app.get("/api/jobs/{key}")
def status(key:str):
    return store.summary(key)


@app.post("/api/jobs/{key}/cancel")
def cancel_job(key:str):
    return store.cancel(key)


@app.post("/api/jobs/{key}/retry")
def retry(key:str):
    result=store.retry(key)
    wake.set()
    return result


@app.post("/api/jobs/{key}/pin")
def pin(key:str,value:bool=True):
    return store.pinned(key,value)


@app.get("/api/jobs/{key}/video")
def video(key:str,download:bool=False):
    row=status(key)
    if row["state"]!="done":
        raise HTTPException(409,"视频尚未生成")
    movie=store.folder(key)/'video.mp4'
    if not movie.is_file() or movie.is_symlink():raise HTTPException(404,"找不到成片")
    name=re.sub(r'[^\w -]','',row['name'])[:55] or '带货精灵'
    return FileResponse(movie,media_type="video/mp4",filename=name+".mp4" if download else None)


@app.get('/api/history/preview')
def history(days:int=Query(7,ge=0,le=3650),scope:Literal['all','unsuccessful']='unsuccessful'):
    return store.history(days,scope)


class Selected(BaseModel):
    keys:list[str]=Field(min_length=1,max_length=500)


@app.post('/api/history/remove')
def remove(data:Selected):
    return store.remove(data.keys)


class Template(BaseModel):
    title:str=Field(min_length=1,max_length=48)
    settings:Settings


@app.get('/api/templates')
def templates():
    return store.list_templates()


@app.post('/api/templates',status_code=201)
def save(data:Template):
    validate_settings(data.settings)
    return store.save_template(data.title,data.settings)


@app.post('/api/templates/{key}/delete')
def delete(key:str):
    return store.delete_template(key)
