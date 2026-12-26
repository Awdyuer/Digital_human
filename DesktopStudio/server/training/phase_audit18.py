"""Audio timing audit on independent, unshifted speaker recordings.

Three entire sources not used by this 256 training run. Use the exported
CPU weights and the production analysis waveform, with no script or per-clip
offset correction. Sweep lookahead while keeping head, references, and
pause timing fixed. No samples from this audit are used for gradient steps.
"""
import sys,json
from pathlib import Path
import numpy as np

CONTAINER=Path('/studio/natural.py').exists()
if CONTAINER:
    sys.path.insert(0,'/studio')
    OUT=Path('/result')
    CACHE=Path('/native')
    TRAINING=Path('/training.json')
else:
    from sequence18 import STUDIO,CACHE,OUT
    sys.path.insert(0,str(STUDIO/'ServerV18'))
    TRAINING=OUT/'training.json'
from natural import NaturalMouth
from linkage import Motion,readout


def evaluate(pose,ix,raw,rest):
    i=np.arange(24,len(pose)-14)
    k=np.int32(np.rint(i*50./24.))
    valid=(abs(i-ix)>=10)&(k<len(raw)-7)
    i,k=i[valid],k[valid]
    active=np.max(rest[k[:,None]+np.arange(-2,3)],axis=1)<.015
    groups=np.floor(i/144).astype(int)
    stats=[]
    for lead in [-1,0,1,2]:
        shifted=raw[np.clip(np.arange(len(raw))+lead,0,len(raw)-1)]
        m=Motion(12)
        cues=np.zeros(6)
        y=[]
        for t,q in enumerate(shifted):
            shape=(0.,.38,-.03) if rest[t]>=.998 else q
            y.append(m.advance(t/50.,shape,cues,float(rest[t]),300.,0.).gap)
        y=np.asarray(y)
        def measure(s):
            observed=pose[i[s],1]
            pred=y[k[s]]
            return dict(frames=len(observed),r=round(float(np.corrcoef(pred,observed)[0,1]),5),
                        mae=round(float(np.mean(abs(observed-pred))*220),4))
        values=[measure(active&(groups==u)) for u in range(5) if (active&(groups==u)).sum()>=22]
        stats.append(dict(lead_ms=lead*20,all=measure(np.ones(len(k),bool)),
                          active=measure(active),intervals=values))
    return stats


def run():
    split=json.loads(TRAINING.read_text('utf8'))['split']
    report={}
    keys=('C01','C04','C07')
    if not set(keys).isdisjoint(split):
        raise ValueError('Audit sources must be separate from model development')
    if not CONTAINER:
        from sequence18 import ROOT,extract
        sys.path.insert(0,str(ROOT/'.offline/reviewmp'))
        for key in keys:
            extract((key,ROOT/f'女主播_H3_模板广场版_{key[1:]}.mp4'))
    for key in keys:
        f=CACHE/key
        pose=np.load(f/'pose.npy')
        ix=np.argmin(pose[:28,1]+.20*abs(pose[:28,3]-np.median(pose[:,3])))
        ref=np.load(f/'frames.npy',mmap_mode='r')[ix]
        wave=np.load(f/'wave.npy')
        driver=NaturalMouth(wave,dict(detail=True))
        assert driver.net.get_providers()==['CPUExecutionProvider']
        rest=driver.rest[::2]
        rows=[]
        for i in range(len(rest)):
            rows.append(readout(driver.infer(ref,i/50.)))
            if i%500==499:print(key,i+1,'frames',flush=True)
        stats=evaluate(pose,ix,np.array(rows),rest)
        report[key]=stats
        print(key,[x['active'] for x in stats],flush=True)
        (OUT/'audit18.json').write_text(json.dumps(report,indent=2),'utf8')


if __name__=='__main__':run()
