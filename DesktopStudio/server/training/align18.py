"""Screen additional native close-ups against the prior audio-to-image alignment.
Do not fit offsets on validation/test takes. Their V1.6 cuts are immutable.
"""
from sequence18 import ROOT, STUDIO, CACHE, OUT, EXTRA, pairs
import json,sys
import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0,str(ROOT/'FeatherTalk'))
from data_utils.feather_hubert.feather_hubert import load_feather_hubert,get_feather_hubert_from_16k_speech
from model import load_visual_model
from sequence18 import agreement


@torch.no_grad()
def screen():
    torch.set_num_threads(3)
    hubert=load_feather_hubert(ROOT/'FeatherTalk/feather_hubert.pth')
    model=load_visual_model(str(STUDIO/'review16/temporal/feathertalk_192-temporal.pth'),'cuda').eval()
    output=[]
    for num in EXTRA:
        key=f'C{num:02}'
        src=CACHE/key
        wave=np.load(src/'wave.npy')
        pose=np.load(src/'pose.npy')
        raw=np.load(src/'frames.npy',mmap_mode='r')
        feat=get_feather_hubert_from_16k_speech(wave,hubert).cpu().numpy()
        np.save(src/'features.npy',feat)
        n=min(len(feat)//2,int(len(raw)/24*25))
        # One constant closed reference. A prediction cannot learn anything
        # from the current visual or its neighbours.
        r=int(np.argmin(pose[:,1]+.32*abs(pose[:,3])))
        img=torch.from_numpy(raw[r].copy()).to('cuda').permute(2,0,1)[None].float()/255.
        img=F.interpolate(img,192,mode='area')
        mask=img.clone()
        mask[:,:,5:179,5:185]=0
        x=torch.cat([img,mask],1)
        audio=torch.from_numpy(np.pad(feat,((20,24),(0,0)))).to('cuda')
        def compact(z):
            return F.adaptive_avg_pool2d(z.mean(1,True)[:,:,40:96,48:144],(8,12)).flatten(1).cpu().numpy()
        pred=[];real=[]
        for start in range(0,n,12):
            k=np.arange(start,min(n,start+12))
            a=audio[k[:,None]*2+np.arange(40)]
            pred.append(compact(model(x.expand(len(k),-1,-1,-1),a)))
            y=torch.from_numpy(raw[np.rint(k*24/25).astype(int)]).to('cuda').permute(0,3,1,2).float()/255
            real.append(compact(F.interpolate(y,192,mode='area')))
        pred=np.concatenate(pred);real=np.concatenate(real)
        for j in range(5):
            lo=150*j;hi=min(n-1,lo+150)
            a=pred[lo:hi];b=real[lo:hi]
            lag,score,zero=agreement(a,b)
            halves=[agreement(x,y) for x,y in zip(np.array_split(a,2),np.array_split(b,2))]
            if score-zero<.012:lag=0
            use=(score>=.235 and min(h[1] for h in halves)>=.155
                 and all(abs(h[0]-lag)<=2 for h in halves))
            entry=dict(id=key,part=j+1,start=lo,end=hi,lag=lag,score=round(score,4),
                       raw=round(zero,4),halves=[[h[0],round(h[1],3)] for h in halves],
                       role='train' if use else 'reject')
            output.append(entry)
            print(entry,flush=True)
    (OUT/'extra.json').write_text(json.dumps(output,indent=2),'utf8')


def assemble():
    cuts=json.loads((ROOT/'lab616/cuts.json').read_text('utf8'))+json.loads((OUT/'extra.json').read_text('utf8'))
    groups={};spans=[];size=0;feats=[];centers=[];labels=[]
    used={}
    for row in cuts:
        if row['role']=='reject':continue
        key=row['id']
        assert groups.setdefault(key,row['role'])==row['role']
        src=CACHE/key
        pose=np.load(src/'pose.npy')
        if key.startswith('M'):
            feat=np.load(ROOT/f'lab614/qc/{key}h.npy').reshape(-1,1024)
        else:feat=np.load(src/'features.npy')
        if key not in used:
            used[key]=sum(len(z) for z in feats)
            feats.append(feat)
        ids,a=pairs(row['start'],row['end'],row['lag'],len(pose),len(feat))
        if len(ids)<34:continue
        assert np.min(pose[ids,0])>265 and np.all(np.diff(ids)==1)
        spans.append(dict(row,lo=size,hi=size+len(ids),first=int(ids[0]),source=(src/'source.txt').read_text()))
        size+=len(ids)
        centers.append(a+used[key])
        labels.append(pose[ids])
    assert {k for k,v in groups.items() if v=='test'}=={'M04','M17'}
    assert {k for k,v in groups.items() if v=='val'}=={'M02','M14'}
    data=np.lib.format.open_memmap(OUT/'roi.npy','w+',dtype='uint8',shape=(size,256,256,3))
    for s in spans:
        raw=np.load(CACHE/s['id']/'frames.npy',mmap_mode='r')
        data[s['lo']:s['hi']]=raw[s['first']:s['first']+s['hi']-s['lo']]
    data.flush()
    np.save(OUT/'audio.npy',np.concatenate(feats))
    np.save(OUT/'centers.npy',np.concatenate(centers))
    np.save(OUT/'pose.npy',np.concatenate(labels))
    (OUT/'spans.json').write_text(json.dumps(spans,indent=2),'utf8')
    print('frames',size,'extra close-ups',sum(r['hi']-r['lo'] for r in spans if r['id'].startswith('C')),flush=True)


if __name__=='__main__':
    if '--assemble' in sys.argv:assemble()
    else:screen()
