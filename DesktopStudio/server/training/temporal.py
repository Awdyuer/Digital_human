"""Five-frame supervision for the native 192px mouth. Training only."""
from pathlib import Path
import numpy as np
import torch

LENGTH=5

def windows(span,disjoint=False):
    """Respect the 20-step acoustic window and 24->25 Hz nearest-frame map."""
    lo,hi=span['lo'],span['hi']
    native=np.rint((np.arange(hi-lo)+span['start']-span['lag'])*24/25).astype(int)
    ids=[]
    # Last target may equal hi-10: its final audio offset is +9.
    for j in range(10,hi-lo-10-LENGTH+2):
        if disjoint and ids and lo+j<ids[-1]+LENGTH:continue
        if np.all(np.diff(native[j:j+LENGTH])==1):ids.append(lo+j)
    return ids

def motion_error(pred,real):
    """Difference of temporal velocities and accelerations inside each sequence."""
    e=pred-real
    v=e[:,1:]-e[:,:-1]
    return v.abs().mean(),(v[:,1:]-v[:,:-1]).abs().mean()

def main():
    import json,time,sys,hashlib
    from prepare_hd import STUDIO,OUT
    from model import load_visual_model,visual_model_config
    import torch.nn.functional as F
    import onnx,onnxruntime as ort
    dev='cuda'
    torch.manual_seed(1606)
    torch.set_num_threads(3)
    torch.backends.cudnn.allow_tf32=True
    rng=np.random.default_rng(1606)
    folder=STUDIO/'review16/temporal'
    folder.mkdir(parents=True,exist_ok=True)
    t0=time.time()
    spans=json.loads((OUT/'spans.json').read_text('utf8'))
    pose=np.load(OUT/'pose.npy')
    ids={'train':[],'val':[],'test':[]}
    groups={};ref={}
    for span in spans:
        name=span['id'];role=span['role']
        assert groups.setdefault(name,role)==role
        k=np.arange(span['lo'],span['hi'])
        for i in windows(span,role!='train'):
            # One consistent identity frame for the whole clip. Avoid nearby
            # mouth shapes and prefer closed, pose-matched references.
            d=np.abs(pose[k,4]-pose[i+2,4])+.38*np.abs(pose[k,5]-pose[i+2,5])
            d+=.32*np.clip(pose[k,3],0,.1)
            d[np.abs(k-(i+2))<14]=np.inf
            if np.isfinite(d).sum()<4:continue
            ref[i]=k[d.argsort()[:4]]
            ids[role].append(i)
    print('GPU',torch.cuda.get_device_name(),{s:len(v) for s,v in ids.items()},flush=True)
    frames=torch.from_numpy(np.load(OUT/'roi.npy')).permute(0,3,1,2).to(dev)
    audio=torch.from_numpy(np.load(OUT/'features.npy')).to(dev)
    delta=torch.arange(-10,10,device=dev)
    def batch(starts,train):
        targets=torch.as_tensor(starts,device=dev)[:,None]+torch.arange(LENGTH,device=dev)
        targets=targets.flatten()
        idx=[ref[i][rng.integers(4) if train else 0] for i in starts]
        ri=torch.as_tensor(idx,device=dev).repeat_interleave(LENGTH)
        y=frames[targets].float()/255.
        r=frames[ri].float()/255.
        if train and rng.random()<.50:r=r.flip(3);y=y.flip(3)
        mask=r.clone()
        mask[:,:,5:179,5:185]=0.
        x=torch.cat([r,mask],1).contiguous(memory_format=torch.channels_last)
        a=audio[targets[:,None]+delta].reshape(-1,40,1024)
        return x,a,y
    base=OUT/'feathertalk_192-sharp.pth'
    net=load_visual_model(str(base),dev).eval().to(memory_format=torch.channels_last)
    for n,p in net.named_parameters():
        p.requires_grad_(n.startswith(('spatial_x3','spatial_x4','spatial_x5','up1','up2','up3','up4','outc','fuse_conv','audio_to_x5')))
    def mae(x):return x.abs().mean()
    def metrics(pred,real):
        x=pred[:,:,35:98,42:150];y=real[:,:,35:98,42:150]
        e=x-y
        gradient=.5*(mae(e[:,:,1:]-e[:,:,:-1])+mae(e[:,:,:,1:]-e[:,:,:,:-1]))
        region=lambda v:v.reshape(-1,LENGTH,*v.shape[1:])
        v,a=motion_error(region(x),region(y))
        # Reduced-frequency motion measures the contour outside the teeth.
        xx,yy=[region(F.avg_pool2d(i,3,2)) for i in (x,y)]
        corners=lambda z:torch.cat([z[...,:14],z[...,-14:]],-1)
        c1,c2=motion_error(corners(xx),corners(yy))
        return torch.stack((mae(e),mae(e[:,:,16:47,18:-18]),gradient,v,a,c1,c2))
    weight=torch.tensor([1.,.43,.83,.62,.38,.45,.33],device=dev)
    @torch.no_grad()
    def evaluate(role):
        rows=[]
        for i in range(0,len(ids[role]),2):
            seq=ids[role][i:i+2]
            x,a,y=batch(seq,False)
            rows.append(metrics(net(x,a).float(),y)*len(seq))
        return (torch.stack(rows).sum(0)*255./len(ids[role])).cpu().numpy()
    opt=torch.optim.AdamW([p for p in net.parameters() if p.requires_grad],lr=1.35e-5,weight_decay=.0001,fused=True)
    def info(v):return np.round(v.astype(float),5).tolist()
    val=evaluate('val')
    report=dict(clip=LENGTH,source=base.name,split=groups,windows={k:len(v) for k,v in ids.items()},
                metrics=['mouth','inner','gradient','velocity','acceleration','outer_velocity','outer_acceleration'],
                baseline_val=info(val),epochs=[])
    print('validation baseline',info(val),flush=True)
    step=0
    best=float('inf')
    ck=folder/'feathertalk_192-temporal.pth'
    for epoch,rate in enumerate([1.35e-5,7.e-6],1):
        for g in opt.param_groups:g['lr']=rate
        order=rng.permutation(ids['train'])
        for j in range(0,len(order),2):
            x,a,y=batch(order[j:j+2],True)
            opt.zero_grad(set_to_none=True)
            with torch.autocast('cuda',dtype=torch.bfloat16):
                z=net(x,a).float()
            error=metrics(z,y)
            loss=error@weight+.21*mae(z-y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            opt.step()
            step+=1
            if step%200==1:print('epoch',epoch,'step',step,'loss',round(loss.item(),5),'elapsed',round(time.time()-t0),flush=True)
        scores=evaluate('val')
        score=float(scores@weight.cpu().numpy())
        report['epochs'].append(dict(epoch=epoch,steps=step,validation=info(scores)))
        print('validation',step,info(scores),flush=True)
        if np.isfinite(score) and score<best:
            best=score
            report.update(best=epoch,best_step=step)
            torch.save(dict(model=net.state_dict(),model_config=visual_model_config(net),step=step,sequence_length=LENGTH),ck)
    # Evaluate the held-out takes only after the checkpoint decision.
    net.load_state_dict(torch.load(str(ck),map_location=dev,weights_only=True)['model'])
    report['v16_test']=info(evaluate('test'))
    selected=net
    net=load_visual_model(str(base),dev).eval().to(memory_format=torch.channels_last)
    report['v15_test']=info(evaluate('test'))
    print('test',report['v15_test'],report['v16_test'],flush=True)
    net=selected.cpu().eval().float()
    x=torch.rand(1,6,192,192);a=torch.randn(1,40,1024)
    dst=folder/'feathertalk_192.onnx'
    torch.onnx.export(net,(x,a),str(dst),input_names=['input','audio'],output_names=['mouth'],opset_version=17,dynamo=False)
    onnx.checker.check_model(str(dst))
    opts=ort.SessionOptions();opts.intra_op_num_threads=2
    ss=ort.InferenceSession(str(dst),opts,providers=['CPUExecutionProvider'])
    out=ss.run(None,{'input':x.numpy(),'audio':a.numpy()})[0]
    with torch.no_grad():error=float(np.max(abs(out-net(x,a).numpy())))
    assert out.shape==(1,3,192,192) and error<.001
    report.update(steps=step,elapsed=round(time.time()-t0,2),onnx_max_abs=error,
                  sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
    (folder/'training.json').write_text(json.dumps(report,indent=2),'utf8')
    print('done',step,report['best'],report['elapsed'],error,flush=True)

if __name__=='__main__':
    from prepare_hd import STUDIO
    import sys
    sys.path.insert(0,str(STUDIO.parent/'FeatherTalk'))
    main()
