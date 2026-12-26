"""Clause timing and deterministic, local shot selection."""
import itertools
import re
from dataclasses import dataclass

import numpy as np

from engine import SINGLE

# Highest-specificity cues first. Choosing "look at the handle" is more
# useful than matching the generic word "look" on every line.
RULES=(
    ('购买引导',r'下单|点开|链接|购买|入手|选购|购物车|去看看|shop now|order now|add to cart|buy now'),
    ('对比',r'对比|比较|两种|两款|一边.+一边|区别|compare|versus|difference'),
    ('左侧展示',r'左边|左侧|on the left'),
    ('右侧展示',r'右边|右侧|on the right'),
    ('局部细节',r'特写|细节|设计|材质|鞋[面底带]|做工|杯盖|壶盖|把手|手柄|接口|插孔|纹理|支架|刷毛|面板|太阳能板|电池板|分层|盒盖|solar panel|细看|凑近|zoom|detail|design|texture|handle|sole|port[s]?\b'),
    ('手上展示',r'手心|手里|手掌|拿起来|掌心|小巧|便携|in my hand|palm|compact'),
    ('使用场景',r'出门|通勤|户外|厨房|露营|办公室|在家|早上|日常|出差|早餐|旅行|上下班|出游|travel|office|camping|kitchen|everyday'),
    ('推荐',r'推荐|喜欢|值得|重点|适合|方便|记住|recommend|favorite|love it'),
    ('开场',r'大家好|家人们|哈喽|欢迎|今天|朋友们|hello|welcome|hi there'),
    ('展示',r'来看|看看|瞧|展示|这款|这双|这把|这一|look|show|check out'),
)
LABEL={v:k for k,v in SINGLE.items()}
LABEL[6]='商品特写'
LABEL[9]='双掌迎宾'  # Keep the old single-action key for saved templates.
MODES={'auto':'柔和运镜','steady':'固定镜头','macro':'细节放大'}


@dataclass(frozen=True)
class Theme:
    group: str
    order: tuple
    hint: str
    floor: tuple = ()

    def sequence(self, kind, count):
        # The first and last beats define the performance. Add the key
        # explanation before the closer, then a supporting shot for long copy.
        opening, support, key, closing = self.floor if kind == 'floor' and self.floor else self.order
        return [opening] + ([support] if count >= 4 else []) + ([key] if count >= 3 else []) + ([closing] if count >= 2 else [])


# Each route stays within one generation of the presenter. Close takes have
# no legs, so floor products get a complete, full-length alternative.
THEMES = {
    '迎宾亮相': Theme('小羽 · 场景组合', (9,10,7,8),
                  '双掌迎宾，最后让商品在右侧亮相。适合新品开场。'),
    '回眸种草': Theme('小羽 · 场景组合', (10,7,8,9),
                  '侧身回眸开场，双掌展开收尾。适合穿搭和日常分享。'),
    '小件托掌': Theme('小羽 · 场景组合', (8,10,9,7),
                  '从画面右侧换到左侧。耳机、牙刷等小件可托在掌上，其他商品按类别陈列。'),
    '大件巡展': Theme('小羽 · 场景组合', (7,8,10,9),
                  '先让出左侧空间，最后双掌展示。直播间的椅子、行李箱会配全身镜头。'),
    '挥手推荐': Theme('经典 · 互动组合', (0,3,2,4),
                  '挥手打招呼，最后竖起拇指。适合亲切的好物分享。'),
    '重点促单': Theme('经典 · 互动组合', (2,3,4,5),
                  '先举指强调卖点，最后指向下方。适合以购买链接收尾的稿件。'),
    '细节精讲': Theme('近景 · 讲解组合', (18,12,15,14),
                  '从低位展示切入，向前递掌收尾。适合讲材质、结构和做工。', (7,10,9,8)),
    '对比测评': Theme('近景 · 讲解组合', (17,15,12,16),
                  '双手交替讲差异，最后展开双手总结。每条视频展示一件商品。', (8,9,7,10)),
}


def intent(text):
    return next((name for name,pattern in RULES if re.search(pattern,text,re.I)),'讲解')


def clauses(text,duration,voiced=None,cues=None):
    """Prefer real TTS segment boundaries. Estimate subclauses between them."""
    entries=cues or [(0.,duration,text)]
    parts=[]
    for start,end,line in entries:
        words=[s.strip() for s in re.split(r'[，。！？、；,:;!?\n]+|(?<!\d)\.(?!\d)',line) if s.strip()]
        if not words:continue
        weights=np.float64([sum(.36 if c.isascii() else 1 for c in s)+.5 for s in words])
        p=np.r_[0.,weights.cumsum()/weights.sum()]
        ts=start+(end-start)*p
        if voiced is not None and len(words)>1:
            time=np.arange(len(voiced))*.02
            lo,hi=np.interp([start,end],time,voiced)
            ts[1:-1]=np.interp(lo+(hi-lo)*p[1:-1],voiced,time)
        for a,b,s in zip(ts,ts[1:],words):
            parts.append((float(a),float(b),s,intent(s)))
    return parts or [(0.,duration,text,'讲解')]


def subject(parts,start,end,detail=False):
    def score(part):
        s,e,_,tag=part
        fraction=max(0,min(e,end)-max(s,start))/max(.22,min(end-start,e-s))
        fact=1.7 if detail and tag=='局部细节' else (.60 if tag!='讲解' else 0.)
        return fraction*(1+fact)-.12*abs((s+e-start-end)*.5)
    return max(parts,key=score)


POINTS_AT=re.compile(r'手里|手上|手掌|手心|掌心|左边|右边|左侧|右侧|in my hand|my palm|on the (?:left|right)',re.I)


def pointed(parts):
    return [(s,e) for s,e,text,_ in parts if POINTS_AT.search(text)]


def follow_hands(timeline, parts, kind, old):
    """Only an explicit hand/side cue may displace an A01–A04 themed beat."""
    intervals = [(a,b) for a,b,k in timeline if k != 6]
    goals = {}
    for s,e,text,_ in parts:
        if not POINTS_AT.search(text):
            continue
        left = re.search(r'左边|左侧|on the left', text, re.I)
        right = re.search(r'右边|右侧|on the right', text, re.I)
        if left and right:
            continue
        if not (left or right) and kind not in ('tiny','small','phone','brush'):
            continue
        overlap, i = max((min(b,e)-max(a,s), i) for i,(a,b) in enumerate(intervals))
        if overlap <= 0:
            continue
        choices = (7,) if left else (8,) if right else (7,8)
        if i not in goals or (len(choices), -overlap) < (len(goals[i][0]), -goals[i][1]):
            goals[i] = (choices, overlap)
    if not goals:
        return timeline

    def score(order):
        # Satisfy the spoken directions first, then retain as much of the
        # chosen routine as possible. Keep the bookends on ties.
        matched = sum(order[i] in allowed for i,(allowed,_) in goals.items())
        kept = sum(1 + (i in (0,len(old)-1)) for i,k in enumerate(order) if old[i] == k)
        return matched, kept, sum(k in old for k in order)
    selected = iter(max(itertools.permutations((7,8,9,10), len(old)), key=score))
    return [(a,b,6 if k == 6 else next(selected)) for a,b,k in timeline]


def choose(timeline,parts,kind,cfg):
    if cfg['mix'] in SINGLE or not cfg.get('follow',True):return timeline
    intervals=[(a,b) for a,b,k in timeline if k!=6]
    old=[k for a,b,k in timeline if k!=6]
    if cfg['mix'] in THEMES and old[0] in (7,8,9,10):
        return follow_hands(timeline,parts,kind,old)
    if cfg['mix'] in ('小羽新版组合','左右展示'):
        allowed=[7,8,9,10]
        # Fixed presenter families avoid face/scale jumps between generated takes.
        prefs={'开场':(9,),'对比':(9,),'局部细节':(7,8),'左侧展示':(7,),
               '右侧展示':(8,),'手上展示':(7,8),'使用场景':(10,),'购买引导':(8,),
               '推荐':(9,10),'展示':(7,8)}
        if kind in ('small','tiny','brush','phone'):
            prefs.update({'展示':(7,8),'局部细节':(7,8),'推荐':(7,8),'使用场景':(8,7)})
    elif cfg['mix']=='自然讲解' and kind!='floor' and cfg.get('studio',True):
        if len(intervals)==1:return timeline
        allowed=[12,13,14,15,16,17,18]
        prefs={'对比':(17,),'购买引导':(13,16),'手上展示':(12,18),
               '展示':(14,),'推荐':(16,),'局部细节':(15,14),'使用场景':(12,18)}
    else:
        # Preserve custom themed mixes. The same timing and gaze cues are
        # still used, without overriding a specifically chosen performance.
        return timeline
    tags=[]
    for start,end in intervals:
        matches=[tag for s,e,_,tag in parts if start<=s<end and e-start>.15]
        primary=next((tag for tag in ('左侧展示','右侧展示','对比','购买引导','手上展示')
                      if tag in matches),None)
        tags.append(primary or subject(parts,start,end)[3])
    def score(combo):
        total=0.
        for i,(a,tag) in enumerate(zip(combo,tags)):
            if a==old[i]:total+=.83
            if a in prefs.get(tag,()):total+=2.2
            if i==0 and kind in ('small','tiny','phone','brush') and a in (7,8):total+=1.7
            if i==0 and a==9:total+=.13
            # Present a large appliance with both arms after an insert if
            # the closing line no longer calls for a pointer or a side.
            if (i>0 and a==9 and kind in ('solar','kettle','pot','floor') and
                    tag in ('讲解','推荐') and cfg['mix']=='小羽新版组合'):
                total+=1.65
            if i==0 and kind=='floor' and a==9:total+=2.4
            if i==0 and tag=='展示' and a==7:total+=.33
            if i>0 and a in (7,8) and combo[i-1] in (7,8):total+=.12
        return total
    order=iter(max(itertools.permutations(allowed,len(intervals)),key=score))
    return [(a,b,6 if k==6 else next(order)) for a,b,k in timeline]


def describe(timeline,parts,cfg,kind=None):
    result=[]
    for a,b,k in timeline:
        start,end,text,tag=subject(parts,a,b,k==6)
        cue=float(np.clip(start+.32,a+.18*(b-a),b-.18*(b-a)))
        result.append(dict(start=round(float(a),3),end=round(float(b),3),
            action=int(k),label=LABEL[k],phrase=text,tag=tag,cue=round(cue,3),
            camera=MODES[cfg.get('motion','auto')] if k==6 else ('托掌' if k in (7,8) and kind in ('small','tiny','brush','phone') else '人物')))
    return result

