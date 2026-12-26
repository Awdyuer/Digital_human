"""Separate the Kokoro DLLs from the video ONNX runtime."""
import sys, re, wave, json, os
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent
sys.path.append(str(root.parent/'.offline/kokoro-env/Lib/site-packages'))
import sherpa_onnx as s

from functools import lru_cache
@lru_cache(1)
def voice():
    d='assets/tts/' if (root/'assets').is_dir() else '../FeatherPocket/V0626/assets/tts/'
    os.chdir(root)
    k=s.OfflineTtsKokoroModelConfig(model=d+'model.int8.onnx',voices=d+'voices.bin',tokens=d+'tokens.txt',
        lexicon=d+'lexicon-zh.txt,'+d+'lexicon-us-en.txt')
    conf=s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(kokoro=k,num_threads=int(os.getenv('STUDIO_THREADS','4'))),
        rule_fsts=','.join(d+name+'-zh.fst' for name in ('date','number','phone')),max_num_sentences=1)
    return s.OfflineTts(conf)

def synth(cfg,output):
    text=cfg['text'].strip()
    if not text or len(text)>600: raise ValueError('请输入 1 至 600 字的文案')
    tts=voice()
    hz=tts.sample_rate
    parts=[]; segments=[]
    for line in re.split(r'(?<=[。！？!?])|\n+|(?<=\.)\s+',text):
        if not re.search(r'[\w\u4e00-\u9fff]',line):continue
        sid=cfg['zh'] if re.search('[一-鿿]',line) or not re.search('[a-zA-Z]',line) else cfg['en']
        a=np.array(tts.generate(line.strip(),sid=sid,speed=cfg['speed']).samples,dtype='f')
        if not len(a) or not np.isfinite(a).all(): raise ValueError('无法朗读该段文字，请核对拼写')
        r=min(len(a)//2,hz//200)
        if r:
            a[:r]*=np.linspace(0,1,r);a[-r:]*=np.linspace(1,0,r)
        if parts: parts.append(np.zeros(hz//20,'f'))
        start=sum(map(len,parts))
        segments.append([round(start/hz,5),round((start+len(a))/hz,5),line.strip()])
        parts.append(a)
        if sum(map(len,parts))>hz*30:raise ValueError('配音超过 30 秒，请精简文案或提高语速')
    if not parts: raise ValueError('请填写能朗读的文字')
    x=np.concatenate(parts)
    with wave.open(str(output),'wb') as f:
        f.setparams((1,2,hz,0,'NONE',''));f.writeframes((x/max(.15,abs(x).max())*29000).astype('<i2').tobytes())
    return segments
if __name__=='__main__':
    request=Path(sys.argv[1]).resolve()
    if request.name=='queue.json':
        for i,cfg in enumerate(json.loads(request.read_text('utf8'))):
            dest=request.parent/f'{i}.wav'
            try:
                part=dest.with_suffix('.part')
                synth(cfg,part)
                part.replace(dest)
            except Exception as e:dest.with_suffix('.err').write_text(str(e),'utf8')
        sys.exit()
    try:synth(json.loads(request.read_text('utf-8-sig')),request.with_suffix('.wav'))
    except Exception as e:
        request.with_suffix('.err').write_text(str(e),'utf8')
        raise
