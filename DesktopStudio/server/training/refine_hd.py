"""Optional short perceptual fine tune with local VGG19 (training only)."""
import train_hd as base
from train_hd import OUT,STUDIO,net192,dev,ids,rng,batch,trainloss,evaluate,visual_model_config
from model import load_checkpoint_state
import torch
from torch import nn
import time,json
from pathlib import Path
torch.manual_seed(1510)
start=time.time()
out=OUT/'feathertalk_192-sharp.pth'
temp=OUT/'sharp'
temp.mkdir(exist_ok=True)
def features():
    ck=STUDIO.parent/'.offline/torch-cache/hub/checkpoints/vgg19-dcbb9e9d.pth'
    weights=torch.load(ck,weights_only=True,map_location='cpu')
    layers=[]
    c=3
    for w in (64,64,0,128,128,0,256,256,256):
        if not w:layers.append(nn.MaxPool2d(2));continue
        layer=nn.Conv2d(c,w,3,padding=1)
        layer.load_state_dict({k:weights[f'features.{len(layers)}.{k}'] for k in ('weight','bias')})
        layers.extend((layer,nn.ReLU()))
        c=w
    return nn.Sequential(*layers).eval().requires_grad_(False).to(dev,memory_format=torch.channels_last)
vgg=features()
net=net192()
net.load_state_dict(load_checkpoint_state(str(OUT/'feathertalk_192.pth')))
net.eval()
for k,v in net.named_parameters():v.requires_grad_(k.startswith(('spatial_x3','up1','up2','up3','up4','outc','fuse_conv')))
opt=torch.optim.AdamW([p for p in net.parameters() if p.requires_grad],lr=1.65e-5,weight_decay=1e-4,fused=True)
# Favour naturally closed reference frames, as in the A01–A04 plates.
for i in ids['train']:
    r=base.refs[i]
    best=r[base.pose[r,3].argsort()[:4]]
    base.refs[i]=base.np.r_[best,best,r[:6]]
mean=torch.tensor([.485,.456,.406],device=dev)[None,:,None,None]
std=torch.tensor([.229,.224,.225],device=dev)[None,:,None,None]
idx=rng.permutation(ids['train'])
for j in range(0,2600,5):
    if j==1700:opt.param_groups[0]['lr']=6.e-6
    x,a,y=batch(idx[j:j+5],True)
    opt.zero_grad(set_to_none=True)
    with torch.autocast('cuda',dtype=torch.bfloat16):
        pred=net(x,a).float()
        patch=torch.cat((pred,y))[:,[2,1,0],30:102,40:152]
        norm=(patch-mean)/std
        f=vgg[:9](norm)
        g=vgg[9:](f)
        def pair(v):
            z,t=v.chunk(2)
            return (z.float()-t.float()).abs().mean()
        perceptual=.011*pair(f)+.008*pair(g)
    loss=trainloss(pred,y)+perceptual
    loss.backward()
    torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
    opt.step()
    if j%400==0:print(j,round(time.time()-start,2),float(loss.detach()),float(perceptual.detach()),flush=True)
val=evaluate(net,'val')
print('val',val,flush=True)
torch.save(dict(model=net.state_dict(),model_config=visual_model_config(net),step=520),out)
base.OUT=temp
test=evaluate(net,'test')
delta=base.deploy(net)
(temp/'perceptual.json').write_text(json.dumps(dict(val=val,test=test,max_abs=delta),indent=2))
print('done',test,delta,flush=True)

