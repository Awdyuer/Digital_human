"""Offline visual speech cues. Audio drives FeatherTalk even when text is absent."""
from functools import lru_cache
import re
import unicodedata
import numpy as np
from engine import A, net, smooth
from prosody import PARAMS

# Closed, rounded, broad, labiodental, spread, sibilant.
GROUPS=('ㄅ ㄆ ㄇ p b m','ㄛ ㄨ ㄩ 我 中 用 ㄡ 又 王 为 文 瓮 元 云 月 u ʊ o O ʷ w',
        'ㄚ ㄞ ㄠ ㄢ ㄤ 压 言 阳 万 要 穵 外 a ɑ æ ɒ ʌ A','ㄈ f v',
        'ㄧ ㄝ ㄟ 阴 应 i ɪ j','ㄙ ㄕ ㄗ ㄓ ㄘ ㄔ ㄒ s z ʃ ʒ ʦ ʣ')
SHAPES={c:i for i,g in enumerate(GROUPS) for c in g.split()}
PUNCT=re.compile(r'[^,.!?;:、\n]+[,.!?;:、]?')
SPLIT=re.compile(r'[一-鿿]+|[a-zA-Z]+(?:\'[a-zA-Z]+)?|[^\s]')

@lru_cache(1)
def timing():
    return net('kokoro_timing')

@lru_cache(1)
def token_ids():
    table={}
    for line in (A/'tts/tokens.txt').read_text('utf8').splitlines():
        key,n=line.rsplit(' ',1)
        table[key]=int(n)
    return table

@lru_cache(2)
def lexicon(zh):
    name='lexicon-zh.txt' if zh else 'lexicon-us-en.txt'
    # Store pronunciation strings, not a list of Python objects for every phone.
    result={}
    with (A/'tts'/name).open(encoding='utf8') as f:
        for line in f:
            key,sep,pron=line.rstrip().partition(' ')
            if sep:result.setdefault(key,pron)
    return result

def transcribe(text):
    phones=[]
    last_en=False
    for word in SPLIT.findall(text):
        if '一'<=word[0]<='鿿':
            lookup=lexicon(True)
            while word:
                n=min(12,len(word))
                while n and word[:n] not in lookup:n-=1
                if n==0:return []
                phones.extend(lookup[word[:n]].split())
                word=word[n:]
            last_en=False
        elif word[0].isascii() and word[0].isalpha():
            pron=lexicon(False).get(word.lower())
            if not pron:return []
            if last_en:phones.append(' ')
            phones.extend(pron.split())
            last_en=True
        elif word in ',.!?;:、':
            phones.append(',' if word=='、' else word)
        else:
            # Dates and abbreviations may be spoken very differently from text.
            return []
    return phones

def predict(text,speaker,speed):
    phones=transcribe(text)
    ids=token_ids()
    if not 1<=len(phones)<510 or any(p not in ids for p in phones):return None
    styles=np.memmap(A/'tts/voices.bin',dtype='f',mode='r').reshape(-1,510,256)
    tokens=np.array([[0]+[ids[t] for t in phones]+[0]],dtype=np.int64)
    spans=timing().run(None,{'tokens':tokens,'style':styles[speaker,len(phones)][None],
                             'speed':np.asarray([speed],'f')})[0][1:-1].astype('f')
    if len(spans)!=len(phones) or not np.isfinite(spans).all():return None
    if phones[-1] in ',.!?;:':
        phones=phones[:-1];spans=spans[:-1]
    if not phones:return None
    # Kokoro includes its terminal padding in the last phone. Re-anchor it
    # to actual non-silent audio after the speech engine's silence trimming.
    spans[-1]=min(spans[-1],5)
    return phones,spans.clip(1,20)

def pauses(power):
    peak=float(np.max(power))
    threshold=max(.00045,min(.011,peak*.026))
    quiet=(power<threshold)
    changes=np.diff(np.r_[0,quiet,0].astype(int))
    return [(a,b) for a,b in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)) if b-a>=8]

def rest_curve(power):
    # All control signals use the same 10 ms clock. Short intra-word gaps
    # must not switch from the spoken mouth to the smiling neutral plate.
    x=np.arange(len(power),dtype='f')+.5
    rest=np.zeros_like(x)
    for a,b in pauses(power):
        length=b-a
        if length<10 and a and b<len(power):continue
        amp=float(smooth((length-9)/6)) if a and b<len(power) else 1.
        ramp=min(15.,max(8.,length*.68))
        front=1 if a==0 else np.clip((x-a+.42*ramp)/ramp,0,1)
        back=1 if b==len(power) else np.clip((b-x+.45*ramp)/ramp,0,1)
        rest=np.maximum(rest,amp*np.minimum(front,back))
    # End on a gentle seal when a synthesized line has little trailing silence.
    if len(power)>10 and np.mean(power[-3:])<.006:
        rest=np.maximum(rest,np.clip((x-len(power)+12)/11,0,1))
    return rest.astype('f')

def cue_plan(power,cfg):
    result=np.zeros((len(power),6),dtype='f')
    entries=cfg.get('_mouth_segments',cfg.get('_segments'))
    if not entries or not (A/'kokoro_timing.onnx').is_file():return result,0
    gaps=pauses(power)
    style=cfg.get('delivery','natural')
    if style=='original':tempo,pace=1.,0.
    elif style in PARAMS:tempo,pace,*_=PARAMS[style]
    else:return result,0
    focus=cfg.get('emphasis') or cfg.get('name','')
    count=0
    for i,(start,end,line) in enumerate(entries):
        speaker=cfg.get('zh',17) if re.search('[一-鿿]',line) or not re.search('[a-zA-Z]',line) else cfg.get('en',0)
        mark=any(s.strip() and s.strip() in line for s in re.split('[，,、;；]',focus))
        delta=-1 if mark else .69 if line.endswith(('!','！')) else .4 if i%2 else -.15
        speed=float(np.clip(cfg.get('speed',1.2)*tempo*(1+pace*delta),.78,1.68))
        normalized=unicodedata.normalize('NFKC',line).replace('。','.')
        words=[s.strip() for s in PUNCT.findall(normalized) if s.strip()]
        if not words or len(words)>24:continue
        guesses=[predict(s,speaker,speed) for s in words]
        weights=[float(v[1].sum()) if v else max(1,len(s))*7. for s,v in zip(words,guesses)]
        lo,hi=round(start*100),min(len(power),round(end*100))
        if hi-lo<5:continue
        edges=[lo]
        for fraction in np.cumsum(weights)[:-1]/sum(weights):
            expected=lo+(hi-lo)*fraction
            possible=[(a+b)/2 for a,b in gaps if edges[-1]+6<a and b<hi-6 and abs((a+b)/2-expected)<min(44,(hi-lo)*.23)]
            edges.append(round(min(possible,key=lambda t:abs(t-expected)) if possible else expected))
        edges.append(hi)
        for L,R,guess in zip(edges,edges[1:],guesses):
            if not guess or R-L<5:continue
            phones,durations=guess
            active=np.flatnonzero(power[L:R]>.009)
            if not active.size:continue
            a,b=L+active[0],L+active[-1]+1
            ratio=(b-a)/max(1,durations.sum()*2.5)
            if not .58<ratio<1.52:continue
            boundaries=a+(b-a)*np.r_[0.,durations.cumsum()]/durations.sum()
            for j,symbol in enumerate(phones):
                k=SHAPES.get(symbol)
                if k is None:continue
                start0,end0=boundaries[j:j+2]
                if j+1<len(phones) and phones[j+1].isdigit():end0=boundaries[j+2]
                if k==0:
                    # Anticipate the release. Anchor the seal to a nearby acoustic
                    # minimum rather than clamping a loud vowel shut.
                    center=float(start0)-1.5
                    u=max(L,round(center)-6);v=min(R,round(center)+6)
                    if u<v:
                        score=power[u:v]/max(.015,float(power[L:R].max()))+.012*(np.arange(u,v)-center)**2
                        center=.38*center+.62*(u+int(np.argmin(score)))
                    radius=6.5 if symbol in ('ㄇ','m') else 5.8
                else:
                    center=.5*(start0+end0)-2.4
                    radius=float(np.clip(.68*(end0-start0)+3,5.5,15))
                u=max(0,round(center-radius));v=min(len(power),round(center+radius)+1)
                if v<=u:continue
                env=smooth(1-abs(np.arange(u,v)-center)/radius)
                result[u:v,k]=np.maximum(result[u:v,k],env)
                count+=1
    return result,count

