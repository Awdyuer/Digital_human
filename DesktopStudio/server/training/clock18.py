"""Inspect 50 Hz timing against native annotated source frames.

Play the original waveform through the production feature extractor, including
silence padding. Keep the identity fixed to avoid motion leaking into the audit.
Compare gap measurements before and after the shot-level state controller.
"""
import json,sys
import numpy as np

from sequence18 import STUDIO,OUT,CACHE

sys.path.insert(0,str(STUDIO/'ServerV18'))
from natural import NaturalMouth
from linkage import Motion,readout


def sweep(observed,pred,centers):
    def stats(x,y,t):
        corr=[float(np.corrcoef(x,y[t+lag])[0,1]) for lag in range(-4,5)]
        return dict(offset_ms=(int(np.argmax(corr))-4)*20,samples=len(x),
                    nominal=round(corr[4],4),best=round(max(corr),4),
                    mae=round(float(abs(x-y[t]).mean()),6))
    z=stats(observed,pred,centers)
    z['halves']=[stats(observed[j],pred,centers[j]) for j in np.array_split(np.arange(len(centers)),2)]
    return z


def audit():
    spans=json.loads((OUT/'spans.json').read_text('utf8'))
    pose=np.load(OUT/'pose.npy')
    refs=np.load(OUT/'roi.npy',mmap_mode='r')
    report=[]
    for key in sorted({r['id'] for r in spans if r['role'] in ('val','test')}):
        pcm=np.load(CACHE/key/'wave.npy')
        mouth=NaturalMouth(pcm,dict(detail=True))
        assert mouth.net.get_providers()==['CPUExecutionProvider']
        for row in [r for r in spans if r['id']==key]:
            lo,hi=row['lo'],row['hi']
            early=np.arange(lo,lo+22)
            ix=early[np.argmin(pose[early,1]+.15*abs(pose[early,3]-np.median(pose[lo:hi,3])))]
            ids=np.arange(max(lo+24,ix+7),hi)
            center=np.rint((ids-lo+row['first'])*50./24).astype(int)+row['lag']*2
            start=center[0]-12
            pred=[]
            motion=Motion(12)
            for j in range(start,center[-1]+6):
                rest=float(mouth.rest[j*2])
                shape=readout(mouth.infer(refs[ix],j/50.))
                applied=(0.,.38,-.03) if rest>=.998 else shape
                state=motion.advance(j/50.,applied,mouth.cues[j*2],rest,280.,0.)
                pred.append([shape[0],state.gap,state.jaw,rest])
            pred=np.asarray(pred)
            centers=center-start
            # Some originals smile with exposed teeth during a pause. The
            # product explicitly requests closed-mouth holds there. Record
            # both all frames and phrases clear of the pause transition.
            active=pred[centers[:,None]+np.arange(-2,3),3].max(1)<.015
            block=dict(take=key+'-'+str(row['part']),frames=len(ids),split=row['role'],
                       raw=sweep(pose[ids,1],pred[:,0],centers),
                       gap=sweep(pose[ids,1],pred[:,1],centers),
                       spoken=sweep(pose[ids[active],1],pred[:,1],centers[active]),
                       jaw=sweep(pose[ids,6],pred[:,2],centers))
            # Absolute chin position depends on face size and expression.
            # Only the relative movement of this signal is meaningful.
            for jj in [block['jaw'],*block['jaw']['halves']]:jj.pop('mae')
            report.append(block)
            print(block['take'],[(z,block[z]['offset_ms'],block[z]['nominal'],block[z]['best'],
                    [a['offset_ms'] for a in block[z]['halves']]) for z in ('raw','gap','spoken')],flush=True)
    (OUT/'clock.json').write_text(json.dumps(report,indent=2),'utf8')


if __name__=='__main__':audit()
