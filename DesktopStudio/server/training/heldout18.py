"""Post-selection CPU lag audit on contiguous held-out audio only.
Use the same fixed reference for both models and the actual 24Hz annotations.
"""
import json,sys
import cv2 as cv
import numpy as np
from sequence18 import OUT,STUDIO
sys.path.insert(0,str(STUDIO/'ServerV18'))
from natural import visual
from linkage import readout


def compare():
    spans=json.loads((OUT/'spans.json').read_text('utf8'))
    ref=np.load(OUT/'roi.npy',mmap_mode='r')
    y=np.load(OUT/'pose.npy')
    centers=np.load(OUT/'centers.npy')
    features=np.load(OUT/'audio.npy')
    offsets=np.arange(-20,20)
    rows=[]
    for seg in spans:
        if seg['role']!='test':continue
        lo,hi=seg['lo'],seg['hi']
        # Use an initially closed, pose-matched reference, skip that
        # reference and its neighbours for all measurements.
        k=np.arange(lo,min(lo+22,hi))
        ix=k[np.argmin(y[k,1]+.15*abs(y[k,3]-np.median(y[lo:hi,3])))]
        ids=np.arange(max(lo+24,ix+7),hi)
        assert np.all(np.isin(np.diff(centers[ids]),[2,3]))
        name=seg['id']+'-'+str(seg['part'])
        block={'take':name,'frames':len(ids),'source_hz':24}
        for n in (192,256):
            session=visual(n)
            assert session.get_providers()==['CPUExecutionProvider']
            img=cv.resize(ref[ix],(n,n),interpolation=cv.INTER_AREA)
            mask=img.copy()
            if n==192:mask[5:179,5:185]=0
            else:mask[7:239,7:247]=0
            x=np.dstack((img,mask)).transpose(2,0,1)[None].astype('f')/255.
            shapes=[]
            for i in ids:
                a=features[centers[i]+offsets]
                z=session.run(None,{'input':x,'audio':a[None]})[0][0]
                shapes.append(readout(z.transpose(1,2,0)*255.))
            pred=np.array(shapes)
            def lag(j,col):
                # Positive offset means that the prediction occurs later.
                actual=y[ids[4:-4],col]
                values=[float(np.corrcoef(actual,pred[4+m:len(ids)-4+m,j])[0,1])
                        for m in range(-4,5)]
                return {'lag_frames':int(np.argmax(values))-4,'correlation':values[4],
                        'offsets':values,'mae':float(np.mean(np.abs(pred[:,j]-y[ids,col])))}
            block[str(n)]=dict(aperture=lag(0,1),width=lag(1,2))
        rows.append(block)
        print(name,len(ids),[(v['aperture']['lag_frames'],round(v['aperture']['correlation'],4),
               v['width']['lag_frames'],round(v['width']['correlation'],4))
               for v in [block['192'],block['256']]],flush=True)
    assert {z['take'][:3] for z in rows}=={'M04','M17'}
    (OUT/'heldout.json').write_text(json.dumps(rows,indent=2),'utf8')


if __name__=='__main__':compare()
