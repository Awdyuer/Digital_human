"""CPU-only framing and shot selection for the product studio."""
import re
import struct
import unicodedata
from functools import lru_cache

import cv2 as cv
import numpy as np

from engine import A, MIX, SINGLE, offsets, smooth, trim
import grounding
import story
from gestures import glance, plan_attention
from gestures import NEW, PALM_STEADY, apply_blink, blink_times, expression, speech_expression

# Keep existing API action names valid, even when the new take has a new label.
MIX['小羽新版组合'] = [9,7,8,10]
MIX['左右展示'] = [7,8,9,10]
MIX.update({name: list(theme.order) for name,theme in story.THEMES.items()})
LABELS = {'右站左展':'A01 · 右站左展','左站右展':'A02 · 左站右展',
          '轻移迎宾':'A03 · 双掌迎宾','侧身回眸':'A04 · 侧身回眸'}


def mix_groups():
    automatic = ['小羽新版组合','左右展示','自然讲解']
    groups = {'自动组合': automatic}
    for name, theme in story.THEMES.items():
        groups.setdefault(theme.group, []).append(name)
    groups['其他组合'] = [name for name in MIX if name not in story.THEMES and name not in automatic]
    groups['单个动作'] = list(LABELS) + [name for name in SINGLE if name not in LABELS]
    return groups

# In a 720-wide composition. Both dimensions are ceilings, never stretch the image.
PROFILES = {
    "tiny": ("首饰", 72, 83, r"耳钉|戒指|首饰|耳环|\b(?:earrings?|rings?|jewelry)\b|แหวน|ต่างหู"),
    "small": ("耳机、魔方等小件", 104, 116, r"耳机|耳塞|魔方|口红|粉饼|air\s*pods?|ear\s*(?:buds?|phones?)|rubik|\b(?:tws|lipstick|cube)\b|หูฟัง|รูบิค"),
    "brush": ("牙刷等长条用品", 238, 102, r"牙刷|tooth\s*brush|\bbrush(?:es)?\b|แปรงสีฟัน"),
    "shoe": ("鞋类", 296, 239, r"鞋|sneaker|shoes?|\bboots?\b|รองเท้า"),
    "phone": ("手机、瓶杯", 152, 238, r"手机|水杯|水瓶|保温杯|iphone|smartphone|\b(?:phones?|cups?|bottles?|mugs?)\b|โทรศัพท์|ขวดน้ำ"),
    "pot": ("蒸锅、厨电", 365, 322, r"蒸锅|炒锅|炖锅|电锅|饭煲|空气炸锅|steamer|rice\s*cooker|air\s*fryer|หม้อ"),
    "power": ("插座、排插", 221, 190, r"插座|排插|插线板|power *strip|socket|ปลั๊ก"),
    "kettle": ("电热水壶", 258, 301, r"电热水壶|烧水壶|水壶|kettle|กาต้มน้ำ"),
    "solar": ("户外灯、投光灯", 300, 344, r"太阳能|投光灯|solar|flood\s*light|โซล่า|โซลา"),
    "floor": ("椅子、行李箱等落地商品", 326, 474, r"椅|行李箱|chair|suitcase|luggage|เก้าอี้|กระเป๋าเดินทาง"),
    "regular": ("常规桌面商品", 252, 278, r""),
}
CATEGORIES = {"auto": "自动匹配", **{k:v[0] for k,v in PROFILES.items()}}


def category(cfg):
    manual = cfg.get("category", "auto")
    if manual != "auto":
        return manual
    for source in (cfg["name"], cfg["text"]):
        text = unicodedata.normalize("NFKC", source).lower()
        text = re.sub(r"[_./\-]+|(?<=\D)(?=\d)", " ", text)
        if re.search(r"椅套|chair\s*cover|ผ้าคลุมเก้าอี้", text):
            return "regular"
        for code, (_, _, _, pattern) in PROFILES.items():
            if pattern and re.search(pattern, text):
                return code
    return "regular"


def orient(item, kind):
    """Keep shape, level long goods and side-facing shoe photos only."""
    if kind not in ("shoe", "brush"):
        return item
    pixels = cv.findNonZero((item[:, :, 3] > 120).astype("uint8"))
    if pixels is None:
        return item
    _, (u, v), angle = cv.minAreaRect(pixels)
    angle = (angle + (90 if u < v else 0) + 90) % 180 - 90
    if max(u, v) < 1.35 * min(u, v) or abs(angle) < 9 or (kind == "shoe" and abs(angle) >= 65):
        return item
    if kind=='shoe':
        # Keep the native three-quarter view. Levelling every photographed
        # shoe sideways makes soles appear to be attached to a wall.
        angle=np.sign(angle)*max(0,abs(angle)-24)
    h, w = item.shape[:2]
    matrix = cv.getRotationMatrix2D((w/2, h/2), angle, 1)
    dims = np.ceil(np.abs(matrix[:, :2]) @ [w, h]).astype(int) + 2
    matrix[:, 2] += (dims - [w, h]) / 2
    return trim(cv.warpAffine(item, matrix, tuple(dims)))


def bounds(kind, size):
    _, width, height, _ = PROFILES[kind]
    max_w, max_h = (374, 562) if kind == "floor" else (535, 398)
    return min(max_w, width * size/100), min(max_h, height * size/100)


def floor_anchor(item, span, cap):
    h, w = item.shape[:2]
    height = min(cap, span*h/w)
    # Leave room in front of the skirting board for rear feet in perspective.
    return 946 + height*.23


def activity(pcm):
    # Locate speech boundaries independently of the subtitle display option.
    rms = np.sqrt(np.mean(np.pad(pcm, (0, -len(pcm) % 320)).reshape(-1, 320)**2, axis=1))
    gate = max(.00045, min(.011, rms.max() * .035))
    active = rms > gate
    edges = np.flatnonzero(np.diff(np.r_[False, ~active, False])).reshape(-1, 2)
    pauses = [(i+j)*.01 for i,j in edges if j-i >= 5]
    return np.cumsum(np.where(active, 1., .17)), np.array(pauses)


def cues(text, duration, voiced):
    positions = []
    parts = [s.strip() for s in re.split(r"[，。！？、；,:;.!?\n]+", text) if s.strip()]
    weights = [sum(.36 if c.isascii() else 1 for c in s) + .7 for s in parts]
    for i, start in enumerate(np.cumsum(weights)[:-1], 1):
        f = start / sum(weights)
        t = f*duration if voiced is None else np.interp(f*voiced[-1], voiced, np.arange(len(voiced))*.02)
        detail = re.search(r"看|细节|设计|材质|鞋面|鞋底|做工|杯盖|接口|纹理|detail|look|design|texture", parts[i], re.I)
        positions.append((float(t), .75 if detail else .22))
    return positions


def actions(cfg, kind, n):
    name = cfg["mix"]
    if name in SINGLE:
        return [SINGLE[name]] * n
    if name in story.THEMES:
        return story.THEMES[name].sequence(kind, n)
    seq = MIX[name][:]
    if name in ('小羽新版组合','左右展示'):
        if name=='小羽新版组合' and kind in ('tiny','small','phone','brush'):
            seq = [7,8,9,10]
        return seq[:n]
    if cfg["studio"] and kind == "floor":
        seq = list(dict.fromkeys([a for a in seq if a < 11] + [7, 8, 9, 3]))
    elif name == "自然讲解" and cfg["studio"]:
        # Use the consistent medium-close camera family, rather than alternating
        # between the full-length and face close-up sources mid-sentence.
        if re.search(r"对比|比较|两款|两种|compare|versus", cfg["text"], re.I):
            seq = [17, 14, 12, 13, 16]
        elif kind in {"small", "tiny", "phone"}:
            seq = [12, 14, 17, 13, 16]
        elif kind in {"solar", "pot"}:
            seq = [17, 14, 15, 13, 16]
        else:
            seq = [14, 17, 15, 13, 16]
    if n > 1 and re.search(r"下单|链接|购买|入手|选购|shop now|order now", cfg["text"], re.I):
        return seq[:n-1] + [seq[-1]]
    return seq[:n]


def shots(cfg, duration, kind, pcm):
    """Every source change goes through a real product insert, never two faces."""
    single = cfg["mix"] in SINGLE
    n = int(np.ceil(duration/9.75)) if single else 1 + sum(duration >= x for x in (6.6, 15.7, 23.9))
    seq = actions(cfg, kind, n)
    voiced, pauses = activity(pcm) if pcm is not None else (None, np.empty(0))
    parts=story.clauses(cfg["text"],duration,voiced,cfg.get('_segments'))
    if n==1:
        return story.choose([(0.,duration,seq[0])],parts,kind,cfg)
    marks=[(s,1.25 if tag=='局部细节' else .27) for s,_,_,tag in parts[1:]]
    pointing=story.pointed(parts) if cfg.get('follow',True) else []
    insert = min(2.05, duration/(n*2.4))
    fps = cfg.get("fps", 25)
    insert = round(insert * fps)/fps
    palm_limits = None
    if (cfg['mix']=='小件托掌' and n==2 and not pointing
            and kind in ('small','tiny','phone','brush')):
        # The right palm settles later than the left. Prefer moving the
        # product cut slightly over showing a held item fading into view.
        left, right = [int((PALM_STEADY[k][1]-PALM_STEADY[k][0])*fps/24) for k in seq]
        frames = int(np.ceil(duration*fps-1e-6))
        gap = max(round(insert*fps), frames-left-right)
        if gap <= round(2.5*fps):
            insert = gap/fps
            palm_limits = ((frames-gap-right)/fps, left/fps)
    talk = (duration - (n-1)*insert)/n
    result, start = [], 0.
    for i, action in enumerate(seq[:-1]):
        target = talk + (talk+insert)*i
        remaining = n-i-1
        # Reserve enough time either side for a natural uninterrupted gesture.
        lo = max(start+2.24, duration-remaining*(9.7+insert), target-1.45)
        hi = min(start+9.7, duration-remaining*(2.24+insert), target+1.45)
        if palm_limits:
            lo,hi = max(lo,palm_limits[0]),min(hi,palm_limits[1])
        choices = [(float(np.clip(target, lo, hi)), 0.)]
        choices += [(t, bonus) for t,bonus in marks if lo <= t <= hi]
        choices += [(t, 1.) for t in pauses if lo <= t <= hi]
        # Do not leave the presenter just when the viewer is being
        # directed to a specific hand. The earliest legal return or the
        # first pause after that line can be better than its first word.
        for s,e in pointing:
            choices.extend((float(np.clip(t,lo,hi)),.18) for t in (s-insert,e)
                           if lo-.55<=t<=hi+.55)
        def rank(option):
            t, bonus = option
            cue = max((b for m,b in marks if abs(m-t)<.38), default=0.)
            exit_pause = .32 if np.any(abs(pauses-t-insert)<.15) else 0.
            hidden=sum(max(0,min(t+insert,e)-max(t,s)) for s,e in pointing)
            return bonus + cue + exit_pause - .45*abs(t-target) - 3.6*hidden
        cut = round(max(choices, key=rank)[0]*fps)/fps
        result.extend([(start, cut, action), (cut, cut+insert, 6)])
        start = cut+insert
    result.append((start, duration, seq[-1]))
    if pointing:
        # If the gesture extends beyond the legal cut, shorten the insert
        # slightly. Keep both face shots within the 10-second source and
        # retain at least 1.1 s to read the detail. Round away from speech.
        for j in range(1,len(result)-1,2):
            l,_,left=result[j-1]
            a,b,_=result[j]
            _,r,right=result[j+1]
            for s,e in pointing:
                if min(b,e)<=max(a,s):continue
                u=float(np.ceil(e*fps+1)/fps)
                v=float(np.floor(s*fps)/fps)
                if s<=a and u<=l+9.7 and b-u>=1.1:a=u
                elif e>=b and v>=r-9.7 and v-a>=1.1:b=v
            result[j-1]=(l,a,left)
            result[j]=(a,b,6)
            result[j+1]=(b,r,right)
    return story.choose(result,parts,kind,cfg)


@lru_cache(18)
def motion(a):
    # Header only, no video decoding or runtime face detector.
    with (A / f"action{a}.bin").open("rb") as stream:
        poses = []
        for pos, _ in offsets(a):
            stream.seek(pos + 12)
            poses.append(struct.unpack(">3i", stream.read(12)))
    raw = np.asarray(poses, dtype="f")
    return cv.GaussianBlur(raw, (1, 25), 5, borderType=cv.BORDER_REPLICATE)


# Seconds measured on the 24 fps packed takes. In particular, the downward
# point only appears after ~3 s, later than a whole short closing shot.
GESTURE_PEAK = {0:2.55, 2:2.25, 3:4.5, 4:2.65, 5:4.45,
                12:3.25, 14:1.65, 15:6.45, 16:5.25, 17:4.8, 18:3.3}


def setup(take, length, floor, offset=0., pauses=None, blink=True, themed=False):
    trajectory = motion(take.a)
    end = int(np.ceil(24*length))
    take.themed = themed
    if take.a in NEW:
        # A short shot needs to show the open palm even if the source starts
        # with both hands resting. A04 starts turning after its first 2 s.
        focus = {7:4.75, 8:5.1, 9:4.9, 10:5.3}[take.a]
        take.start = float(np.clip(focus-length*.5,0,9.94-length))
    elif themed and take.a in GESTURE_PEAK:
        take.start = float(np.clip(GESTURE_PEAK[take.a]-length*.5,0,9.94-length))
    preferred = round(take.start*24)
    # Enter and exit near a forward gaze without removing the turn within a take.
    candidates = np.arange(max(0, preferred-9), min(239-end, preferred+12)+1)
    if len(candidates):
        turn = np.abs(take.lip[:, 40])
        score = turn[candidates] + turn[candidates+end] + abs(candidates-preferred)*.012
        take.start = float(candidates[score.argmin()]/24)
    if themed and take.a in PALM_STEADY:
        lo,hi = PALM_STEADY[take.a]
        if end <= hi-lo:
            take.start = float(np.clip(round(take.start*24),lo,hi-end)/24)
        else:
            # Longer holds include a real hand lift/release. Keep the
            # maximum usable interval without stretching or looping motion.
            take.start = float(np.clip((lo+hi)/48-length*.5,0,9.94-length))
    first = int(round(take.start*24))
    take.anchor = take.get(first)[1].copy()
    take.track = trajectory
    take.base = np.median(trajectory[first:first+end+1], axis=0)
    take.blinks = blink_times(take,length,offset,pauses if pauses is not None else np.empty(0)) if blink else []
    if floor and take.room:
        grounding.locate(take,first)


def _camera_push(phase):
    """A small eased push followed by a settle, shared by presenter shots.

    The source actions already contain the head and hand motion.  Camera
    motion therefore stays deliberately below five percent so it supports
    the gesture without making the presenter appear to bounce or jump at a
    cut.  Returning zero for the fixed-camera mode keeps that mode exact.
    """
    phase=float(np.clip(phase,0.,1.))
    push=float(smooth(min(1.,phase/.72)))
    settle=float(smooth((phase-.72)/.28))
    return .75*push-.38*settle


def camera(take, time, phase, floor):
    """Damp sideways drift and add a restrained, eased push-in."""
    w, x, y = take.base
    pos = min(239., 24*(time+take.start))
    k = min(238, int(pos))
    moving = take.track[k] + (take.track[k+1]-take.track[k])*(pos-k)
    if getattr(take,'steady',False):
        phase=0.
        moving=take.base
    push=_camera_push(phase)
    if floor:
        scale = min(.788, 86/w)
        target = {8:213,9:452}.get(take.a,507)
        center = sum(take.soles)*.5 if take.soles else x
        return scale, target-center*scale, grounding.STAND-take.ground*scale
    x += .43*(moving[1]-x)
    if take.a in (7,8,9):
        # Preserve the empty display half and the full fingertips on both sides.
        scale = {7:1.15,8:1.15,9:1.015}[take.a]*(1+.035*push)
        target = {7:493,8:227,9:360}[take.a]
        return scale, target-x*scale, 302-y*scale
    if take.a==10:
        # The full-height source matches A01-A03. Leave shoulder and arm
        # room when cutting back to the host from a detail insert.
        scale=1.45*(1+.04*push)
        return scale,360-x*scale,332-y*scale
    if getattr(take, 'themed', False) and take.a < 6:
        # At the legacy crop the wave exits the side of frame and both
        # the supporting palms and the purchase gesture fall behind the desk.
        scale = (1.29 if take.a == 5 else 1.39)*(1+.04*push)
        return scale, 360-x*scale, 271-y*scale
    if getattr(take, 'themed', False) and take.a in (12,14,15):
        # Only the outstretched-hand take has intact side margins. Keep
        # the other two edge-to-edge so cropped sleeves never float.
        scale = (.92 if take.a == 14 else 1.)*(1+.03*push)
        return scale, 360*(1-scale), -90 if take.a == 14 else -105
    close = take.a >= 11
    scale = np.clip(201/w, 1.04 if close else 1.52, 2.08)
    scale *= 1+.045*push
    dx = 360-x*scale
    if close:
        dx = np.clip(dx, 720*(1-scale), 0)
    dy = max(797-992*scale, 369-y*scale, 49-(y-1.53*w)*scale)
    return scale, dx, dy


@lru_cache(6)
def soft_room(q, floor, flat, background='studio'):
    from compose import room
    b = room(q, floor, background)
    # Lower the camera towards the tabletop for flat items, so they stay
    # entirely on wood instead of crossing the wall/table horizon.
    old = round((924 if floor else 795)*q)
    horizon = 763 if floor else (399 if flat else 709)
    y = round(horizon*q)
    b = np.vstack((cv.resize(b[:old], (b.shape[1], y)),
                   cv.resize(b[old:], (b.shape[1], len(b)-y))))
    blur = cv.resize(cv.GaussianBlur(cv.resize(b, (180,320)), (0,0), 3), (b.shape[1], len(b)))
    fade = np.clip((np.arange(len(b))/q - horizon+60)/115, 0, 1).astype("f")
    return (blur*(1-fade[:,None,None])+b*fade[:,None,None]).astype("uint8")


def closeup(kind, index, phase, flat):
    # Alternate a gentle push and pull. A close-up is a different camera,
    # independent of the product's calibrated size in the host shot.
    z = smooth(phase if index % 2 == 0 else 1-phase)
    if kind == "floor":
        return 360, 1002, 510+82*z, 674+97*z
    if flat:
        return 360, 739 if kind == "brush" else 803, 527+118*z, 332
    return 360, 944, 442+105*z, 568+106*z
