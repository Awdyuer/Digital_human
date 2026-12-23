from pathlib import Path
import numpy as np,cv2 as cv,av,json,sys
root=Path('WindowsV031/作品')
dest=Path('review031');dest.mkdir(exist_ok=True)
def writejpg(path,image):Path(path).write_bytes(cv.imencode('.jpg',image)[1].tobytes())
results=[]
for p in sorted(root.glob('*.mp4')):
    name=p.stem.split('_')[1]
    with av.open(str(p)) as f:
        s=f.streams.video[0];fps=float(s.average_rate);frames=s.frames
        if fps!=50:name+='CPU'
        record=dest/(name+'.json')
        if (dest/(name+'.jpg')).exists() and record.exists() and json.loads(record.read_text('utf8'))['file']==p.name:
            results.append(json.loads(record.read_text('utf8')));continue
        times=[];thumbs=[];sample=[];s.thread_type='AUTO'
        assert (s.width,s.height)==(1080,1920)
        for i,b in enumerate(f.decode(video=0)):
            times.append(b.time)
            if i in [int(frames*fraction) for fraction in (.06,.27,.45,.61,.69,.91)]:
                im=b.to_ndarray(format='bgr24')
                thumbs.append(cv.resize(im,(198,352),interpolation=cv.INTER_AREA))
                if len(thumbs)==1:writejpg(str(dest/(p.stem+'.jpg')),cv.resize(im,(360,640),interpolation=cv.INTER_AREA))
        assert frames==len(times) and np.allclose(np.diff(times),1/fps,atol=.0001)
    with av.open(str(p)) as f:
        a=f.streams.audio[0];audio=np.concatenate([b.to_ndarray().ravel() for b in f.decode(audio=0)])
        assert audio.std()>.001 and abs(len(audio)/a.rate-frames/fps)<.06
    rec=dict(name=name,file=p.name,frames=frames,fps=fps,seconds=frames/fps,audio=round(len(audio)/a.rate,3))
    record.write_text(json.dumps(rec,ensure_ascii=False),'utf8');results.append(rec)
    writejpg(str(dest/(name+'.jpg')),np.hstack(thumbs))
print(results)
