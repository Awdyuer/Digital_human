"""Learn to measure normalized aperture, width and corner height on native crops.

This model observes the decoded mouth. It never sees text, absolute image
coordinates, action numbers, or the previous speaker's jaw.
"""
import hashlib,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from sequence18 import OUT


class Meter(nn.Module):
    def __init__(self):
        super().__init__()
        layers=[]
        prev=3
        for c in [16,24,40,56]:
            layers.extend([nn.Conv2d(prev,c,3,2,1,bias=False),nn.BatchNorm2d(c),nn.SiLU(),
                           nn.Conv2d(c,c,3,1,1,bias=False),nn.BatchNorm2d(c),nn.SiLU()])
            prev=c
        self.features=nn.Sequential(*layers)
        self.read=nn.Sequential(nn.Flatten(),nn.Linear(56*4*6,72),nn.SiLU(),nn.Linear(72,3))
        self.register_buffer('offset',torch.tensor([[.055,.36,-.028]]))
        self.register_buffer('scale',torch.tensor([[.035,.046,.015]]))

    def forward(self,bgr):
        return self.offset+self.scale*self.read(self.features((bgr-.5)*4))


def tile(im):
    return F.avg_pool2d(im[:,:,32:144,32:224],2)


def train():
    torch.set_num_threads(3)
    torch.manual_seed(1801)
    torch.backends.cudnn.allow_tf32=True
    torch.backends.cuda.matmul.allow_tf32=True
    spans=json.loads((OUT/'spans.json').read_text('utf8'))
    frames=np.load(OUT/'roi.npy',mmap_mode='r')
    tiles=[]
    for i in range(0,len(frames),128):
        batch=torch.from_numpy(frames[i:i+128].copy()).to('cuda').permute(0,3,1,2)
        tiles.append(tile(batch.float()/255.))
    images=torch.cat(tiles)
    target=torch.from_numpy(np.load(OUT/'pose.npy')[:,[1,2,7]]).to('cuda')
    groups={k:torch.as_tensor(np.concatenate([np.arange(r['lo'],r['hi']) for r in spans
              if r['role']==k]),device='cuda') for k in ['train','val','test']}
    net=Meter().to('cuda',memory_format=torch.channels_last)
    opt=torch.optim.AdamW(net.parameters(),lr=.002,fused=True)
    steps=20
    scheduler=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=.0025,epochs=steps,
                       steps_per_epoch=(len(groups['train'])+95)//96,pct_start=.1)
    @torch.no_grad()
    def check(k):
        net.eval()
        z=torch.cat([net(images[g]) for g in groups[k].split(128)])
        err=(z-target[groups[k]]).abs()
        return err.mean(0).tolist(),torch.quantile(err,.95,dim=0).tolist()
    best=float('inf')
    path=OUT/'mouth_meter.pth'
    for epoch in range(steps):
        net.train()
        order=groups['train'][torch.randperm(len(groups['train']),device='cuda')]
        for idx in order.split(96):
            x=images[idx]
            if torch.rand(())<.5:x=x.flip(3)
            # Simulate soft 144 and 192 model lips and production illumination.
            if torch.rand(())<.4:
                size=int(torch.randint(34,54,()))
                x=F.interpolate(F.interpolate(x,(size,round(size*96/56)),mode='area'),
                                (56,96),mode='bilinear',align_corners=False)
            x=(x+torch.randn(len(idx),3,1,1,device='cuda')*.021+
                torch.randn(len(idx),1,1,1,device='cuda')*.045+torch.randn_like(x)*.008)
            opt.zero_grad(set_to_none=True)
            pred=net(x)
            loss=F.smooth_l1_loss((pred-target[idx])/net.scale,torch.zeros_like(pred),beta=.14)
            loss.backward()
            opt.step()
            scheduler.step()
        mean,p95=check('val')
        score=mean[0]*3+mean[1]+mean[2]
        if score<best:
            best=score
            torch.save(net.state_dict(),path)
            selected=epoch+1
        print('epoch',epoch+1,'val MAE',np.round(mean,5),'p95',np.round(p95,5),flush=True)
    net.load_state_dict(torch.load(path,weights_only=True))
    test=check('test')
    net=net.eval().cpu()
    x=torch.rand(1,3,56,96)
    dst=OUT/'mouth_meter.onnx'
    torch.onnx.export(net,(x,),str(dst),input_names=['patch'],output_names=['geometry'],
                      opset_version=17,dynamo=False)
    import onnxruntime as ort
    session=ort.InferenceSession(str(dst),providers=['CPUExecutionProvider'])
    delta=np.max(np.abs(session.run(None,{'patch':x.numpy()})[0]-net(x).detach().numpy()))
    assert delta<1.e-4 and test[0][0]<.008
    report=dict(selected=selected,labels=['aperture','width','corner'],test_mae=test[0],
                test_p95=test[1],onnx_delta=float(delta),sha256=hashlib.sha256(dst.read_bytes()).hexdigest())
    (OUT/'meter.json').write_text(json.dumps(report,indent=2),'utf8')
    print(report,flush=True)


if __name__=='__main__':train()
