"""Train a small CPU observer on the exact 40-point inner/outer lip contours.

All point coordinates are measured in units of the original face span. The
network operates AFTER the visual decoder, independent of the source track.
"""
import hashlib
import json
import time
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from geometry20 import OUT,BASE,groups,FLIP

SCALE=256*152/144
CENTER=49.2*256/144
SAMPLES=64


def tile(x):
    return F.avg_pool2d(x[:,:,24:152,16:240],2)


def grid():
    ys=(torch.arange(16)*8+28-CENTER)/SCALE
    xs=(torch.arange(28)*8+20-128)/SCALE
    y,x=torch.meshgrid(ys,xs,indexing='ij')
    return torch.stack((x,y),dim=2).reshape(1,448,2)


class Detector(nn.Module):
    def __init__(self):
        super().__init__()
        layers=[]
        prev=3
        for n,stride in [(16,2),(24,1),(40,2),(48,1),(48,1),(56,1),(64,1)]:
            layers.extend([nn.Conv2d(prev,n,3,stride,1,bias=False),nn.BatchNorm2d(n),nn.SiLU()])
            prev=n
        self.encoder=nn.Sequential(*layers)
        self.head=nn.Conv2d(prev,40,1)
        self.register_buffer('grid',grid())
    def logits(self,x):
        return self.head(self.encoder((x-.5)*4)).flatten(2).float()
    def forward(self,x):
        return self.logits(x).softmax(-1)@self.grid


def dataset():
    spans=json.loads((BASE/'spans.json').read_bytes())
    ids=groups(spans)
    x=np.load(BASE/'roi.npy',mmap_mode='r')
    data=[]
    for i in range(0,len(x),128):
        b=torch.from_numpy(x[i:i+128].copy()).cuda().permute(0,3,1,2)
        data.append(tile(b.float()/255.))
    y=torch.from_numpy(np.load(OUT/'landmarks.npy')[:,:40,:2].copy()).cuda()
    return spans,ids,torch.cat(data),y


def augment(x,y,rng):
    # A shifted, slightly stretched face must produce shifted coordinates.
    # Otherwise the centred native training crops can leak the target origin.
    if rng.random()<.5:
        x=x.flip(3)
        y=y[:,FLIP]*y.new_tensor([-1,1])
    scale=torch.rand(len(x),1,2,device=x.device)*.17+.90
    dx=(torch.rand_like(scale)-.5)*x.new_tensor([.125,.075])
    y=y*scale+dx
    origin=x.new_tensor([0.,88.-CENTER])/SCALE
    shift=(origin-dx)/scale-origin
    theta=torch.cat([torch.diag_embed(1/scale[:,0]),(shift[:,0]*SCALE/x.new_tensor([112,64])).unsqueeze(-1)],2)
    uv=F.affine_grid(theta,x.shape,align_corners=False)
    x=F.grid_sample(x,uv,padding_mode='border',align_corners=False)
    if rng.random()<.58:
        k=int(rng.integers(25,57))
        x=F.interpolate(F.interpolate(x,(k,round(1.75*k)),mode='bilinear',align_corners=False),
                        (64,112),mode='bilinear',align_corners=False)
    x=x+torch.randn(len(x),3,1,1,device=x.device)*.022+torch.randn(len(x),1,1,1,device=x.device)*.05
    x=x+(x-x.mean((2,3),keepdim=True))*torch.randn(len(x),1,1,1,device=x.device)*.12
    return x+torch.randn_like(x)*.008,y


def export(net,dst,x):
    import onnx,onnxruntime as ort
    m=net.cpu().eval().float()
    x=x.cpu().float()
    torch.onnx.export(m,x,str(dst),input_names=['patch'],output_names=['contour'],
                      opset_version=17,dynamo=False)
    onnx.checker.check_model(str(dst))
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=2
    session=ort.InferenceSession(str(dst),opt,providers=['CPUExecutionProvider'])
    res=session.run(None,{'patch':x.numpy()})[0]
    delta=float(np.max(np.abs(res-m(x).detach().numpy())))
    if delta>.0001 or not np.isfinite(res).all():
        raise ValueError(f'bad detector export {delta}')
    return delta


def main():
    t=time.monotonic()
    rng=np.random.default_rng(2001)
    torch.set_num_threads(3)
    torch.manual_seed(2001)
    torch.backends.cudnn.allow_tf32=True
    torch.backends.cuda.matmul.allow_tf32=True
    spans,ids,images,target=dataset()
    n=Detector().to('cuda',memory_format=torch.channels_last)
    opt=torch.optim.AdamW(n.parameters(),lr=.002,weight_decay=1e-4,fused=True)
    batches=(len(ids['train'])+SAMPLES-1)//SAMPLES
    epochs=36
    schedule=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=.0025,epochs=epochs,
            steps_per_epoch=batches,pct_start=.095)
    path=OUT/'lip_points.pth'
    pose=np.load(BASE/'pose.npy')
    side=ids['train'][abs(pose[ids['train'],3])>.047]
    if len(side)<100:raise ValueError('inadequate side pose coverage')
    print('start',len(ids['train']),'side',len(side),flush=True)
    @torch.no_grad()
    def check(role):
        n.eval()
        pred=torch.cat([n(images[p]) for p in np.array_split(ids[role],9)])
        err=(pred-target[ids[role]]).abs()*220
        mae=err.mean(0)
        peak=float(mae[4:7,0].mean())
        corner=float(mae[[0,10],0].mean())
        score=float(peak+corner+.65*mae.mean())
        return dict(mae220=mae.tolist(),p95220=torch.quantile(err,.95,dim=0).tolist(),
                    cupid=peak,corners=corner,score=score)
    best=np.inf
    progress=[]
    for epoch in range(epochs):
        n.train()
        order=rng.permutation(ids['train'])
        # Overrepresent rare profiles while retaining front-facing negatives.
        order[::5]=rng.choice(side,len(order[::5]))
        for k in range(0,len(order),SAMPLES):
            i=order[k:k+SAMPLES]
            x,y=augment(images[i],target[i],rng)
            opt.zero_grad(set_to_none=True)
            with torch.autocast('cuda',dtype=torch.bfloat16):
                logits=n.logits(x)
            wanted=(-.5*((n.grid[:,None]-y[:,:,None])/.019).square().sum(-1)).softmax(-1)
            heat=-(wanted*logits.log_softmax(-1)).sum(-1).mean()
            pred=logits.softmax(-1)@n.grid
            pos=F.smooth_l1_loss((pred-y)*100,torch.zeros_like(y),beta=.25)
            loss=heat+1.45*pos
            loss.backward()
            torch.nn.utils.clip_grad_norm_(n.parameters(),2.,error_if_nonfinite=True)
            opt.step()
            schedule.step()
        val=check('val')
        if val['score']<best:
            best=val['score'];selected=epoch+1
            torch.save(n.state_dict(),path)
        row={k:round(v,5) for k,v in val.items() if k in ['cupid','corners','score']}
        progress.append(row)
        print(epoch+1,row,'seconds',round(time.monotonic()-t,1),flush=True)
    n.load_state_dict(torch.load(path,weights_only=True))
    test=check('test')
    val=check('val')
    dst=OUT/'lip_points.onnx'
    delta=export(n,dst,images[:1])
    report=dict(split={s['id']:s['role'] for s in spans},val=val,test=test,
                onnx_max_abs=delta,epochs=progress,selected=selected,side_frames=len(side),
                elapsed=round(time.monotonic()-t,1),sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
    (OUT/'detector.json').write_text(json.dumps(report,indent=2),'utf8')
    print('test',test['cupid'],test['corners'],'onnx',delta,flush=True)


if __name__=='__main__':main()
