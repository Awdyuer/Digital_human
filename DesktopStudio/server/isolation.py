"""Offline product isolation for photos, existing cutouts and shop pages."""
from dataclasses import dataclass
from functools import lru_cache
import re
import threading

import cv2 as cv
import numpy as np

from engine import net, smooth, trim
from screenshot import Obstruction, hero_rect, find_controls

# The worker and HTTP preview share CPU sessions. Bound concurrent activations;
# do not cache users' images or create per-job inference sessions.
_model= lru_cache(4)(net)
inference_lock=threading.Lock()


@dataclass
class Candidate:
    mask: np.ndarray
    box: tuple
    score: float
    source: str


def _main(alpha):
    """Largest connected component. Keep its true negative space, including handles."""
    count,labels,stats,_=cv.connectedComponentsWithStats((alpha>112).astype('uint8'))
    if count<=1:return np.zeros_like(alpha)
    j=1+int(np.argmax(stats[1:,cv.CC_STAT_AREA]))
    m=(labels==j).astype('uint8')
    keep=cv.dilate(m,np.ones((5,5),'uint8'))
    return alpha*keep


def _proposals(img,detector):
    h,w=img.shape[:2]
    z=640/max(h,w)
    nw,nh=max(1,round(w*z)),max(1,round(h*z))
    l,t=(640-nw)//2,(640-nh)//2
    image=np.full((640,640,3),114,'uint8')
    image[t:t+nh,l:l+nw]=cv.resize(img,(nw,nh),interpolation=cv.INTER_AREA if z<1 else cv.INTER_LINEAR)
    model=_model(detector)
    det,proto=model.run(None,{model.get_inputs()[0].name:image[:,:,::-1].transpose(2,0,1)[None].astype('f')/255})
    y=det[0].T
    score=y[:,4:-32].max(1)
    boxes=[]
    for j in np.argsort(-score)[:600]:
        if score[j]<(.24 if detector=='fastsam-s' else .19):break
        if detector=='yolo11n-seg' and y[j,4:-32].argmax()!=56:continue
        x,c,a,d=y[j,:4]
        rect=(np.array([x-a/2,c-d/2,x+a/2,c+d/2])-[l,t,l,t])/z
        rect=np.clip(rect,0,[w,h,w,h])
        size=(rect[2:]-rect[:2])
        if (size<[w*.072,h*.09]).any() or not .039<size.prod()/(w*h)<.978:continue
        for old,_ in boxes:
            inter=(np.minimum(rect[2:],old[2:])-np.maximum(rect[:2],old[:2])).clip(min=0).prod()
            if inter>.73*max((old[2:]-old[:2]).prod(),size.prod()):break
        else:
            boxes.append((rect,j))
        if len(boxes)>=16:break
    if not boxes:return []
    # Decode all prototypes in one matrix product, then remove letterbox padding.
    maps=(y[[j for rect,j in boxes],-32:]@proto[0].reshape(32,-1)).reshape(-1,160,160)
    result=[]
    for (rect,j),low in zip(boxes,maps):
        l0,t0,r0,b0=np.rint(rect).astype(int)
        pad=max(3,round(max(w,h)*.009))
        x0,y0=max(0,l0-pad),max(0,t0-pad)
        x1,y1=min(w,r0+pad),min(h,b0+pad)
        m=np.zeros((h,w),'uint8')
        mat=np.float32([[nw/(4*w),0,(l+(x0+.5)*nw/w)/4-.5],[0,nh/(4*h),(t+(y0+.5)*nh/h)/4-.5]])
        logits=cv.warpAffine(low,mat,(x1-x0,y1-y0),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
        m[y0:y1,x0:x1]=np.rint(smooth(.53+logits*.31)*255).astype('uint8')
        m=_main(m)
        if not m.any():continue
        bx,by,bw,bh=cv.boundingRect((m>120).astype('uint8'))
        result.append(Candidate(m,(bx,by,bw,bh),float(score[j]),detector))
    return result


def saliency(img):
    model=_model('u2netp')
    arr=cv.resize(img,(320,320))[:,:,::-1].astype('f')/255
    arr=(arr-np.float32([.485,.456,.406]))/np.float32([.229,.224,.225])
    prob=model.run(None,{model.get_inputs()[0].name:arr.transpose(2,0,1)[None]})[0].squeeze()
    return cv.resize(np.rint(smooth((prob-.16)/.67)*255).astype('uint8'),img.shape[1::-1])


def _restore(b,mask):
    """Use original unmodified surroundings; write back only UI pixels."""
    x,y,w,h=cv.boundingRect(mask)
    if min(w,h)<1:return b
    side=max(96,round(2.3*max(w,h)))
    # Fill at image boundaries by a consistent surrounding colour rather
    # than repeating the very banner that should be removed.
    cx=x+w/2;cy=y+h/2
    m=np.float32([[side/256,0,cx-side/2],[0,side/256,cy-side/2]])
    flag=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP
    src=cv.warpAffine(b,m,(256,256),flags=flag,borderMode=cv.BORDER_REPLICATE)
    region=cv.warpAffine(mask,m,(256,256),flags=flag,borderMode=cv.BORDER_REPLICATE)
    holes=cv.dilate((region>0).astype('f'),np.ones((3,3),'uint8'))
    inp=src[:,:,::-1].transpose(2,0,1)[None].astype('f')/255.
    out=_model('lama256').run(None,{'image':inp,'mask':holes[None,None]})[0][0].transpose(1,2,0)[:,:,::-1]
    if not np.isfinite(out).all():raise ValueError('遮挡修复未完成，请改用框选或更换原图')
    mat=cv.invertAffineTransform(m)
    mat[:,2]+=mat[:,:2]@np.float32([x,y])
    tile=cv.warpAffine(out,mat,(w,h),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP)
    crop=b[y:y+h,x:x+w]
    use=mask[y:y+h,x:x+w]>0
    crop[use]=np.clip(tile[use],0,255).astype('uint8')
    return b


def repair(img,icons,check):
    changed=img.copy()
    for icon in icons:
        check()
        if icon.kind=='ribbon':continue
        m=np.zeros(img.shape[:2],'uint8')
        icon.draw(m)
        if icon.kind=='toolbar':
            # Suppress white symbols first, even on controls that partly
            # cover the shape. Restore the full disk only for on-object icons.
            cv.inpaint(changed,m,5,cv.INPAINT_TELEA,dst=changed)
        elif icon.kind in ('play','live'):
            _restore(changed,m)
    return changed


def ranking(candidate,img,blocked,name):
    h,w=blocked.shape
    x,y,bw,bh=candidate.box
    m=candidate.mask>128
    count=int(m.sum())
    density=count/max(1,bw*bh)
    area=count/(w*h)
    cx,cy=(x+bw*.5)/w,(y+bh*.5)/h
    if count<.026*w*h or density<.19 or cy<.14 or cy>.91:return -5.
    edges=(x<=2)+(y<=2)+(x+bw>=w-2)+(y+bh>=h-2)
    cost=1.42*(blocked[m]>0).mean()+.17*edges
    center=.38*abs(cx-.5)+.27*abs(cy-.54)
    reward=0.
    if re.search('鞋|shoe|sneaker',name,re.I):
        reward+=.34*cy
    colors={'红|red':(0,12),'绿|green':(57,28),'蓝|blue':(111,23),'黄|yellow':(28,11),'紫|purple':(143,20)}
    for word,(hue,rad) in colors.items():
        if re.search(word,name,re.I):
            hsv=cv.cvtColor(img,cv.COLOR_BGR2HSV)[m]
            hue_dist=abs(hsv[:,0].astype('i')-hue)
            reward+=.68*np.mean((np.minimum(hue_dist,180-hue_dist)<rad)&(hsv[:,1]>63))
            break
    if candidate.source=='yolo11n-seg':reward+=.44
    return .62*candidate.score+.87*np.sqrt(area)+.31*density-center-cost+reward


def _refine(b,alpha):
    """Snap a narrow uncertain edge to image colours using local guide statistics."""
    h,w=alpha.shape
    x,y,p,q=cv.boundingRect((alpha>82).astype('uint8'))
    if min(p,q)<5:raise ValueError('没有检测到完整主体，请手动框选')
    radius=max(2,min(8,round(min(p,q)*.009)))
    raw=alpha.astype('f')/255
    guide=cv.cvtColor(b,cv.COLOR_BGR2GRAY).astype('f')/255
    def mean(x):
        return cv.boxFilter(x,-1,(2*radius+1,)*2)
    g,a=mean(guide),mean(raw)
    coef=(mean(guide*raw)-g*a)/(mean(guide*guide)-g*g+.0012)
    result=mean(coef)*guide+mean(a-coef*g)
    r=smooth((result-.18)/.64)
    # Keep high-confidence thin structures; don't put opaque patches across openings.
    keep=cv.erode(alpha,np.ones((3,3),'uint8'))>236
    r[keep]=1.
    return np.rint(255*cv.GaussianBlur(r,(3,3),.55)).astype('uint8')


def cross_check(cleaned,alpha,blocked):
    """Constrain a single instance with a second, class-free detector.

    The detectors fail in different ways. For an almost complete shared object
    keep the saliency edges (including hollow handles) but never switch over
    to another product just because its colour is more vivid.
    """
    mask=saliency(cleaned)
    _,labels,stats,_=cv.connectedComponentsWithStats((mask>=128).astype('uint8'))
    visible=alpha>112
    counts=np.bincount(labels[visible].ravel(),minlength=len(stats))
    if len(counts)<2:return alpha
    j=int(1+np.argmax(counts[1:]))
    size=stats[j,cv.CC_STAT_AREA]
    if counts[j]<.62*visible.sum() or counts[j]<.73*size:return alpha
    unit=(labels==j).astype('uint8')
    limit=cv.dilate(unit,np.ones((7,7),'uint8'))
    # A multi-subject shot can produce a single saliency island. Do not
    # expand into it outside the segmentation boundary.
    a,b,c,d=cv.boundingRect(visible.astype('uint8'))
    radius=max(5,round(.045*min(c,d)))
    neighborhood=cv.dilate(visible.astype('uint8'),np.ones((2*radius+1,)*2,'uint8'))
    trusted=np.maximum(neighborhood,(blocked>0).astype('uint8'))
    return mask*limit*trusted


def reflective_spout(alpha,instance):
    """White reflections can split a metallic spout from the kettle.
    Require a narrow, tapering notch with a second mask under it. Never
    bridge through an enclosed handle or invent missing image colours.
    """
    x,y,w,h=cv.boundingRect((alpha>128).astype('uint8'))
    if min(w,h)<85:return alpha
    solid=(alpha>120).astype('uint8')
    count,ids,stats,_=cv.connectedComponentsWithStats(1-solid)
    exterior=np.flatnonzero((stats[:,0]==0)|(stats[:,1]==0)|
            (stats[:,0]+stats[:,2]==alpha.shape[1])|(stats[:,1]+stats[:,3]==len(alpha)))
    holes=np.isin(ids,exterior[exterior!=0])
    width=max(5,round(.10*w))
    seal=cv.morphologyEx(solid,cv.MORPH_CLOSE,np.ones((1,width|1),'uint8'))
    patch=(seal>0)&holes&(instance>68)
    # Require the actual thin side and a solid anchor on the other side.
    count,labels,regions,_=cv.connectedComponentsWithStats(patch.astype('uint8'))
    for i in range(1,count):
        l,t,r,b,size=regions[i]
        if not (.022*w<r<.107*w and .026*h<b<.23*h and .038*h<t-y<.31*h and
                (l<x+.19*w or l+r>x+.81*w) and .20*r*b<size<.89*r*b):continue
        local=labels[t:t+b,l:l+r]==i
        if local[:max(1,b//3)].mean()<1.3*local[-max(1,b//3):].mean():continue
        area=alpha[t:t+b,l:l+r]
        area[local]=255
    return alpha


def support_base(img,alpha,ribbon):
    """Continue only a short broken base next to an observed level bottom."""
    h,w=alpha.shape
    _,y,_,_=ribbon.box
    step=max(2,round(.02*h))
    if y<3*step or y>=h:return
    row=np.flatnonzero(alpha[y-step]>150)
    if len(row)<.20*w or np.ptp(row)>1.14*len(row):return
    left,right=row[0],row[-1]
    # A shiny base is often classified as its reflection on one side.
    # Widen only from confirmed image edges, before computing the outline.
    old=np.flatnonzero(alpha[y-4*step]>140)
    if len(old)>.32*w and np.ptp(old)<1.1*len(old):
        dl,dr=left-old[0],old[-1]-right
        if max(dl,dr)>.14*w and abs(min(dl,dr))<.086*w:
            raw=cv.cvtColor(img,cv.COLOR_BGR2GRAY)
            edge=np.abs(cv.Sobel(raw,cv.CV_32F,1,0,ksize=3)[y-4*step:y].mean(0))
            side=old[0] if dl>dr else old[-1]
            low,high=max(0,side-2*step),min(w,side+2*step)
            index=low+int(edge[low:high].argmax())
            if edge[index]>40:
                if dl>dr:left=min(left,index+1)
                else:right=max(right,index-1)
                alpha[y-4*step:y,left:right+1]=255
    # Work in silhouette space. Only mirror the *outline* of the base,
    # not the product's markings, labels or texture.
    top=y-step
    tab=alpha[top:,left:right+1]>140
    depth=np.where(tab.any(0),len(tab)-np.argmax(tab[::-1],0),0)
    if depth.max()<=step or depth.max()>.14*h:return
    ref=np.maximum(depth,depth[::-1]).astype('f')
    ref=cv.GaussianBlur(ref[None],(0,1),max(1,w*.009)).ravel()
    rows=np.arange(len(tab))[:,None]
    fill=(rows<ref[None]-1)&(rows>=step)&~tab
    spatial=np.zeros_like(alpha)
    ribbon.draw(spatial)
    fill&=spatial[top:,left:right+1]>0
    # Do not turn pale floor shadows into the dark body of a product.
    if fill.sum()>.03*alpha.size:return
    colors=img[top:,left:right+1]
    origin=colors[:step].astype('f').mean(0)
    strength=np.clip((np.linalg.norm(colors.astype('f')-origin[None],axis=2)-35)/55,0,1)
    colors[fill]=((1-strength[:,:,None])*colors+strength[:,:,None]*origin[None])[fill]
    alpha[top:,left:right+1][fill]=255


def open_frame(img, alpha):
    """On a light catalogue backdrop, resolve holes between dark frame tubes."""
    h,w=alpha.shape
    gray=cv.cvtColor(img,cv.COLOR_BGR2GRAY)
    x,y,d,k=cv.boundingRect((alpha>128).astype('uint8'))
    region=np.zeros_like(alpha)
    region[y+round(.28*k):y+k,x:x+d]=255
    band=cv.dilate(alpha,np.ones((11,11),'uint8'))
    outside=(region>0)&(band<32)
    fg=(alpha>128)&(region>0)
    if (outside.sum()<.04*k*d or np.median(gray[outside])<210 or
        not fg.any() or np.median(gray[fg])>96):
        return alpha
    # Preserve the bars connected to the seat even where downsampling
    # erased them in the instance mask. Reject white holes and bright haloes.
    stroke=np.rint(255*smooth((206-gray.astype('f'))/115)).astype('uint8')
    result=np.minimum(band,stroke)
    result[region==0]=alpha[region==0]
    return _main(result)


def separate_frame(alpha, primary, choices):
    """Where two chairs touch, use the seat-only mask to refuse scraps
    of the other chair. Preserve supports that continue up from below."""
    x,y,w,h=primary.box
    seats=[]
    peers=[]
    for c in choices:
        if c is primary:continue
        u,v,a,b=c.box
        if .68*w<a<1.27*w and abs(v-y)<.14*h:
            if c.source=='fastsam-s' and abs(u-x)<.10*w and .45*h<b<.84*h:
                if np.count_nonzero((c.mask>127)&(alpha>127))>.74*np.count_nonzero(c.mask>127):
                    seats.append(c)
            if c.source==primary.source and .71*h<b<1.23*h and .52*w<abs(u-x)<w:
                peers.append(c)
    if not seats or not peers:return alpha
    fabric=max(seats,key=lambda c:c.score)
    reach=max(2,round(.008*w))
    cloth=cv.dilate(fabric.mask,cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*reach+1,)*2))
    end=fabric.box[1]+fabric.box[3]
    exposed=(alpha>90)&(cloth<112)
    # Starting just below the seat, follow narrow tubes up to the junction.
    # The path must continue through foreground, with bounded horizontal drift.
    origin=min(len(alpha)-1,end+round(.08*h))
    support=np.zeros_like(alpha)
    support[origin:]=alpha[origin:]
    for j in range(origin-1, max(0,end-int(.32*h)), -1):
        last=support[j+1]
        spread=cv.dilate(last[None,:],np.ones((1,5),'uint8'))[0]
        support[j]=np.where(exposed[j],np.minimum(spread,alpha[j]),0)
    keep=np.maximum(cloth,cv.dilate(support,np.ones((3,3),'uint8')))
    # Limit the correction to the overlap of neighbouring detections.
    out=alpha.copy()
    for peer in peers:
        u,v,a,b=peer.box
        # Limit to the low edge of the seat. The opposite end of a
        # reclining chair has upright rear tubes beyond its fabric mask.
        border=np.s_[y:y+round(.26*h),max(0,u-reach):u+a+reach]
        if np.count_nonzero(fabric.mask[border]>127)>.012*w*h:continue
        part=np.s_[y+round(.28*h):origin,max(0,u-reach):u+a+reach]
        out[part]=np.minimum(out[part],keep[part])
    if np.count_nonzero(out>110)<.90*np.count_nonzero(alpha>110):return alpha
    return out



def complete_case(img,alpha):
    """Re-detect an open charging case in context, excluding shop headlines."""
    x,y,w,h=cv.boundingRect((alpha>100).astype('uint8'))
    if w<=h*1.28 or w<90 or y<.4*w:return alpha
    l,t=max(0,x-round(.16*w)),max(0,y-round(.58*w))
    r,b=min(img.shape[1],x+round(1.16*w)),min(len(img),y+h+2)
    mask=_main(saliency(img[t:b,l:r]))
    area=mask>103
    xx,yy,ww,hh=cv.boundingRect(area.astype('uint8'))
    ref=alpha[t:b,l:r]>128
    if (ref.sum()*.73<(area&ref).sum() and area.sum()<ref.sum()*2.5 and
        .82*w<ww<1.18*w and hh>1.28*h):
        new=np.zeros_like(alpha)
        new[t:b,l:r]=mask
        # The inside of a white charging case is solid. A low-contrast
        # hollow is often the earbud recess, not a hole through its lid.
        if np.median(img[alpha>154])>185:
            n,ids,stats,_=cv.connectedComponentsWithStats((new<80).astype('uint8'))
            for i in range(1,n):
                u,v,du,dv,size=stats[i]
                if (l<u and t<v and u+du<r and v+dv<y and size<.04*w*w):
                    new[ids==i]=255
        return new
    return alpha


def paired_panel(img,alpha,choices):
    """Add a blue PV panel directly behind one floodlight, never its neighbour."""
    x,y,w,h=cv.boundingRect((alpha>128).astype('uint8'))
    hsv=cv.cvtColor(img,cv.COLOR_BGR2HSV)
    cells=cv.inRange(hsv,(92,39,20),(134,255,208))
    for c in choices:
        l,t,d,k=c.box
        if not (.60*w<d<1.28*w and .22*h<y-t<.84*h and
                -.13*w<l-x<.45*w and y<t+k<y+.85*h):continue
        seen=(c.mask>120)
        if (cells[seen]>0).mean()<.41:continue
        # Bound to the flat part of the panel; omit bright overlapping
        # promotional copy, which cannot be reconstructed faithfully.
        blue=cells[t:y,l:l+d].astype('f')/255
        good=np.flatnonzero(blue.mean(1)>.70)
        if len(good)<.11*h:continue
        top=t+int(good[0])
        panel=c.mask.copy()
        panel[:top]=0
        panel[(hsv[:,:,2]>135)&(hsv[:,:,1]>141)&(cells==0)]=0
        merged=np.maximum(alpha,panel)
        merged[:y+int(.13*h),:max(0,l-3)]=np.where(
            cells[:y+int(.13*h),:max(0,l-3)]>0,0,merged[:y+int(.13*h),:max(0,l-3)])
        return merged
    return alpha


def isolate(img,settings,check=lambda:None):
    source=img
    roi=settings.get('crop')
    if roi:
        h,w=img.shape[:2]
        x,y,r,b=np.rint(np.array(roi)*[w,h,w,h]).astype(int)
        if not (0<=x<r<=w and 0<=y<b<=h and min(r-x,b-y)>=12):
            raise ValueError('框选区域过小')
        source=img[y:b,x:r].copy()
    report={'source':'original','options':1,'selection':0,'repairs':[],'review':False}
    if not settings.get('auto',True):
        return trim(source.copy()),report
    if (source[:,:,3]<60).mean()>.025:
        report['source']='alpha'
        return trim(source.copy()),report
    rect=hero_rect(img)
    controls=[]
    if rect:
        left,top,right,end=rect
        controls=find_controls(img[top:end,left:right])
        if not roi:
            source=img[top:end,left:right].copy()
        else:
            # Keep the original play-button radius even when a manual
            # crop clips the circle itself.
            localized=[]
            for icon in controls:
                ax,ay,bx,by=icon.box
                box=(left+ax-x,top+ay-y,left+bx-x,top+by-y)
                if box[2]>0 and box[3]>0 and box[0]<r-x and box[1]<b-y:
                    localized.append(Obstruction(icon.kind,box,icon.disk))
            controls=localized
            rect=None
    elif not roi and .78<len(source)/source.shape[1]<1.31 and source.shape[1]>=190:
        candidate=find_controls(source)
        if len(candidate)>1 or any(c.kind in ('live','play') for c in candidate):
            rect=(0,0,source.shape[1],len(source))
            controls=candidate
    view=np.ascontiguousarray(source[:,:,:3])
    name=settings.get('name','')
    with inference_lock:
        check()
        icons=controls
        blocked=np.zeros(view.shape[:2],'uint8')
        for icon in icons:icon.draw(blocked)
        if rect:report['hero']=list(map(int,rect))
        if icons:report['controls']=sorted({icon.kind for icon in icons})
        cleaned=repair(view,icons,check) if icons else view
        if not rect and not roi:
            alpha=saliency(cleaned)
            report['source']='u2netp'
        else:
            check()
            choices=_proposals(cleaned,'fastsam-s')
            if re.search('椅|chair',name,re.I):
                choices.extend(_proposals(cleaned,'yolo11n-seg'))
            ranks=sorted(((ranking(c,cleaned,blocked,name),c) for c in choices),key=lambda z:z[0],reverse=True)
            ranks=[(score,c) for score,c in ranks if score>.51]
            report['ranks']=[(round(float(sc),2),list(map(int,c.box))) for sc,c in ranks[:5]]
            if not ranks:
                alpha=_main(saliency(cleaned))
                report.update(source='u2netp',review=True)
            else:
                selection=int(settings.get('subject',0))
                if not 0<=selection<min(len(ranks),5):raise ValueError('商品选项已变更，请重新预览')
                best=ranks[selection][1]
                alpha=best.mask.copy()
                report.update(source=best.source,selection=selection,options=min(len(ranks),5))
                if len(ranks)>1 and ranks[0][0]-ranks[1][0]<.12:report['review']=True
            ribbons=[]
            for icon in icons:
                check()
                icon_mask=np.zeros_like(alpha)
                icon.draw(icon_mask)
                overlap=(icon_mask>0)&(alpha>110)
                if icon.kind=='ribbon' and not overlap.any():continue
                if not overlap.any():continue
                if icon.kind not in report['repairs']:report['repairs'].append(icon.kind)
                if icon.kind=='ribbon':
                    ribbons.append(icon)
                    _restore(cleaned,icon_mask)
                    report['review']=True
                elif icon.kind=='toolbar':
                    _restore(cleaned,cv.dilate(icon_mask,np.ones((11,11),'uint8')))
                if icon.kind in ('play','live') or overlap.sum()>.075*(alpha>110).sum():
                    report['review']=True
            if re.search('运动鞋|帆布鞋|sneakers?|trainers?|跑鞋',name,re.I):
                # White printing inside a closed shoe is not transparent.
                count,labels,stats,_=cv.connectedComponentsWithStats((alpha<140).astype('uint8'))
                size=np.count_nonzero(alpha>128)
                for i in range(1,count):
                    x0,y0,w0,h0,n=stats[i]
                    if (x0>0 and y0>0 and x0+w0<alpha.shape[1] and
                        y0+h0<len(alpha) and n<.014*size):
                        alpha[labels==i]=255
            elif re.search('耳机|耳塞|air *pod|ear *buds?|หูฟัง',name,re.I):
                alpha=complete_case(cleaned,alpha)
            elif re.search('太阳能|solar|โซลา|โซล่า',name,re.I) and choices:
                alpha=paired_panel(cleaned,alpha,choices)
            elif report['source']=='yolo11n-seg':
                alpha=open_frame(cleaned,alpha)
                alpha=separate_frame(alpha,best,choices)
            elif alpha.mean()>76 or ribbons:
                alpha=cross_check(cleaned,alpha,blocked)
                if ranks and re.search('水壶|茶壶|烧水|kettle|teapot|กาต้มน้ำ',name,re.I):
                    alpha=reflective_spout(alpha,best.mask)
                for ribbon in ribbons:support_base(cleaned,alpha,ribbon)
            alpha=_main(alpha)
        check()
        if np.mean(alpha>110)<.006:
            raise ValueError('未能可靠分离主体，请框选商品或关闭自动抠图')
        matte=_refine(cleaned,alpha)
    return trim(np.dstack((cleaned,matte))),report

