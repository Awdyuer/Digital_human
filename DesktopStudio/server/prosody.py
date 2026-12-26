"""Local Kokoro phrasing, accent envelopes and real timing for the shot planner."""
import re
import wave

import numpy as np


STYLES={'natural':'自然推荐','warm':'温柔分享','energetic':'活力带货','clear':'清晰讲解','original':'原声节奏'}
PARAMS={
    # tempo, pace contrast, phrase gap, stressed dB, pitch movement (semitones)
    'natural':(1.,.038,.125,1.15,.28),
    'warm':(.955,.034,.175,.95,.21),
    'energetic':(1.047,.064,.085,1.80,.44),
    'clear':(.98,.022,.152,1.06,.15)
}


def units(text):
    # Keep decimal prices, product identifiers and English abbreviations
    # intact. Avoid asking TTS to pronounce tiny orphaned fragments.
    group=''
    for s in re.split(r'(?<=[。？！!?；;])|(?<=[，,、])(?=\D)|(?<=\.)\s+|\n+',text):
        if not re.search(r'\w',s):continue
        if group and bool(re.search('[一-鿿]',group))!=bool(re.search('[一-鿿]',s)):
            yield group.strip()
            group=''
        group+=s
        if len(group.strip())<10 and group[-1] in '，,、':continue
        if len(group)>140:
            pieces=re.split(r'(?<=\s)|(?<=、)',group)
            chunk=''
            for p in pieces:
                if chunk and len(chunk)+len(p)>118:
                    yield chunk.strip()
                    chunk=''
                chunk+=p
            group=chunk
        if group.strip():yield group.strip()
        group=''
    if group.strip():yield group.strip()


def shape(x,sr,line,style,emphasis,first):
    """Natural, bounded stress, no audio overlays. Accent locations within
    one utterance are approximate; the segment duration is sample-exact."""
    _,_,_,boost,pitch=PARAMS[style]
    peak=np.max(np.abs(x),initial=0)
    active=np.flatnonzero(abs(x)>max(.0014,.012*peak))
    if len(active)<max(8,.006*sr):raise ValueError('没有读出有效语音，请检查文字')
    x=x[max(0,active[0]-round(.029*sr)):active[-1]+round(.06*sr)]
    n=len(x)
    beat=np.arange(n,dtype='f')/n
    question=line.endswith(('?','？'))
    force=line.endswith(('!','！'))
    words=[s for s in re.split('[,，、;；\\n]+',emphasis) if s.strip()]
    weights=np.array([1. if not c.isascii() else (.08 if c.isspace() else .38)
                      for c in line],dtype='f')
    align=np.r_[0.,weights.cumsum()]/max(.01,weights.sum())
    focus=np.zeros(n,'f')
    for term in words[:10]:
        for found in re.finditer(re.escape(term.strip()),line,flags=re.I):
            start,end=align[found.start()],align[found.end()]
            if end<=start:continue
            center=.5*(start+end)
            width=float(np.clip((end-start)*.4,.060,.20))
            focus=np.maximum(focus,np.exp(-.5*((beat-center)/width)**2))
    intro=np.exp(-.5*((beat-.17)/.16)**2) if first else 0.
    close=np.exp(-.5*((beat-.885)/.094)**2)
    # Tiny smooth pitch bends. Do not flatten Mandarin word tones or replace
    # intonation by chunk-by-chunk pitch steps.
    height=.65*intro+(.96 if question else -.52)*close+.8*focus
    ratio=np.exp2(pitch*height/12)
    u=np.cumsum(ratio,dtype='float64')
    u=(u-u[0])*((n-1)/max(.001,u[-1]-u[0]))
    voice=np.interp(u,np.arange(n),x).astype('f')
    gain=boost*(focus+.29*intro+(.48 if force else -.23)*close)
    voice*=np.power(10.,gain/20)
    r=min(n//2,round(.006*sr))
    if r:
        fade=np.sin(np.linspace(0,np.pi*.5,r,dtype='f'))**2
        voice[:r]*=fade
        voice[-r:]*=fade[::-1]
    return voice


def render(cfg,dest,tts):
    style=cfg.get('delivery','natural')
    tempo,pace,pause,_,_=PARAMS[style]
    hz=tts.sample_rate
    emphasis=cfg.get('emphasis','') or cfg.get('name','')
    parts=[]
    data=[]
    cursor=0
    previous=''
    for i,line in enumerate(units(cfg['text'].strip())):
        chinese=re.search(r'[一-鿿]',line) or not re.search('[a-zA-Z]',line)
        sid=cfg['zh'] if chinese else cfg['en']
        important=any(term.strip().lower() in line.lower() for term in re.split('[，,、;；]',emphasis) if term.strip())
        delta=(-1. if important else .69 if line.endswith(('!','！')) else .4 if i%2 else -.15)
        speed=float(np.clip(cfg['speed']*tempo*(1+pace*delta),.78,1.68))
        x=np.asarray(tts.generate(line,sid=sid,speed=speed).samples,dtype='f')
        if not x.size or not np.isfinite(x).all():raise ValueError('无法朗读该段，请核对拼写')
        x=shape(x,hz,line,style,emphasis,i==0)
        if parts:
            weight=1.4 if previous.endswith(('？','?')) else .55 if previous.endswith(('，',',','、')) else 1.
            space=round(hz*weight*pause)
            parts.append(np.zeros(space,'f'))
            cursor+=space
        parts.append(x)
        data.append([round(cursor/hz,5),round((cursor+len(x))/hz,5),line])
        cursor+=len(x)
        if cursor>30*hz:raise ValueError('配音超过 30 秒，请精简文案或提高语速')
        previous=line
    if not parts:raise ValueError('请填写能朗读的口播稿')
    x=np.concatenate(parts)
    x=x*(.88/max(.13,abs(x).max()))
    with wave.open(str(dest),'wb') as f:
        f.setparams((1,2,hz,0,'NONE',''))
        f.writeframes(np.rint(x*32767).astype('<i2').tobytes())
    return data

