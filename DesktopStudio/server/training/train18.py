"""Native 256px FeatherTalk refinement on supervised, consecutive 9-frame clips.

Audio and the original encoder stay frozen. Training and validation use
disjoint videos; validation picks the checkpoint before the paired test.
"""
from sequence18 import OUT, STUDIO, ROOT, LENGTH, SIZE, windows
import hashlib,json,sys,time
import numpy as np
import torch
import torch.nn.functional as F
from torch import nn
from meter18 import Meter,tile
sys.path.insert(0,str(ROOT/'FeatherTalk'))
from model import Model,load_checkpoint_state,visual_model_config

BASE=STUDIO/'review16/temporal/feathertalk_192-temporal.pth'
LABELS=['lips','inner','edge','velocity','acceleration','corners','teeth','lower_face',
        'opening','width','seam','enamel_motion']
WEIGHTS=[1.,.55,.84,.65,.31,.38,.36,.29,.34,.16,.12,.15]


def selections(spans,pose):
    refs={};roles={'train':[],'val':[],'test':[]}
    group={}
    for row in spans:
        role=row['role']
        assert group.setdefault(row['id'],role)==role
        lo,hi=row['lo'],row['hi']
        k=np.arange(lo,hi)
        for i in windows(lo,hi,role!='train'):
            mid=i+LENGTH//2
            cost=abs(pose[k,3]-pose[mid,3])+.45*abs(pose[k,4]-pose[mid,4])
            cost+=.51*np.maximum(pose[k,1]-.007,0.)
            cost[abs(k-mid)<14]=np.inf
            if np.isfinite(cost).sum()<4:continue
            refs[i]=k[cost.argsort()[:4]]
            roles[role].append(i)
    return group,roles,refs


def inputs(x,n):
    if n==192:x=F.interpolate(x,192,mode='area')
    mask=x.clone()
    if n==192:mask[:,:,5:179,5:185]=0.
    else:mask[:,:,7:239,7:247]=0.
    return torch.cat([x,mask],1).contiguous(memory_format=torch.channels_last)


def vgg_features():
    # Early features only for oral texture. No VGG dependency at inference.
    ck=ROOT/'.offline/torch-cache/hub/checkpoints/vgg19-dcbb9e9d.pth'
    weights=torch.load(ck,weights_only=True,map_location='cpu')
    layers=[];prev=3
    for c in [64,64,0,128,128]:
        if not c:
            layers.append(nn.MaxPool2d(2))
            continue
        conv=nn.Conv2d(prev,c,3,padding=1)
        conv.load_state_dict({j:weights[f'features.{len(layers)}.{j}'] for j in ('weight','bias')})
        layers.extend([conv,nn.ReLU()])
        prev=c
    return nn.Sequential(*layers).eval().requires_grad_(False).to('cuda',memory_format=torch.channels_last)


def main():
    torch.manual_seed(1806)
    rng=np.random.default_rng(1806)
    torch.set_num_threads(3)
    torch.backends.cudnn.allow_tf32=True
    torch.backends.cuda.matmul.allow_tf32=True
    t0=time.time()
    folder=OUT
    spans=json.loads((OUT/'spans.json').read_text('utf8'))
    pose=np.load(OUT/'pose.npy')
    group,ids,refs=selections(spans,pose)
    print(torch.cuda.get_device_name(),{k:len(x) for k,x in ids.items()},flush=True)
    # Keep the native crops in host memory. Only one sequence and one
    # reference image per batch need to be transferred to the training GPU.
    frames=torch.from_numpy(np.load(OUT/'roi.npy')).permute(0,3,1,2)
    geometry=torch.from_numpy(pose[:,[1,2,7]]).cuda()
    centers=torch.from_numpy(np.load(OUT/'centers.npy')).cuda()
    features=torch.from_numpy(np.load(OUT/'audio.npy')).cuda()
    offsets=torch.arange(-20,20,device='cuda')
    meter=Meter().cuda()
    meter.load_state_dict(torch.load(OUT/'mouth_meter.pth',map_location='cuda',weights_only=True))
    meter=meter.eval().requires_grad_(False)
    vgg=vgg_features()
    mean=torch.tensor([.485,.456,.406],device='cuda')[None,:,None,None]
    std=torch.tensor([.229,.224,.225],device='cuda')[None,:,None,None]
    weight=torch.tensor(WEIGHTS,device='cuda')
    def batch(i,train):
        u=refs[i][rng.integers(4) if train else 0]
        y=frames[i:i+LENGTH].cuda().float()/255
        r=frames[u:u+1].cuda().float()/255
        if train and rng.random()<.5:r=r.flip(3);y=y.flip(3)
        if train and rng.random()<.32:
            # The full body takes can have ~40 native pixels across the lips.
            r=F.interpolate(F.interpolate(r,int(rng.integers(98,170)),mode='area'),
                            SIZE,mode='bilinear',align_corners=False)
        a=features[centers[i:i+LENGTH,None]+offsets]
        return r,a,y,geometry[i:i+LENGTH]

    def make(n):
        m=Model(image_size=n)
        m.load_state_dict(load_checkpoint_state(str(BASE)))
        m=m.eval().to('cuda',memory_format=torch.channels_last)
        for name,p in m.named_parameters():
            p.requires_grad_(name.startswith(('spatial_x3','spatial_x4','spatial_x5','up1','up2',
                                             'up3','up4','outc','fuse_conv','audio_to_x5')))
        return m

    def render(m,r,a):
        enc=m.encode_image(inputs(r,m.image_size))
        y=m.decode_features(*(v.expand(len(a),-1,-1,-1) for v in enc),a)
        return y.float() if m.image_size==SIZE else F.interpolate(y.float(),SIZE,mode='bicubic',align_corners=False)

    def mae(x):return x.abs().mean()
    def metrics(z,y,g):
        e=z-y
        lips=e[:,:,46:132,56:200]
        core=e[:,:,68:110,80:176]
        cheek=e[:,:,58:199,20:236]
        grad=.5*(mae(lips.diff(dim=2))+mae(lips.diff(dim=3)))
        vel=lips.diff(dim=0)
        acc=vel.diff(dim=0)
        corner=torch.cat([vel[:,:,:,:32],vel[:,:,:,-32:]],3)
        # Soft tooth confidence is computed on the *real* inside-mouth crop,
        # never assigned from output brightness or a fixed replacement texture.
        target=y[:,:,68:110,80:176]
        lum=target.mean(1,keepdim=True)
        red=target[:,2:3]-target[:,1:2]
        enamel=((lum-.33)*6).clamp(0,1)*((.19-red)*9).clamp(0,1)
        enamel*=((g[:,0:1,None,None]-.009)*43).clamp(0,1)
        tooth=(core.abs()*enamel).mean()/(enamel.mean()+.10)
        tooth_v=(core.diff(dim=0).abs()*torch.maximum(enamel[:-1],enamel[1:])).mean()/(enamel.mean()+.10)
        geom=(meter(tile(z))-g).abs().mean(0)
        return torch.stack([mae(lips),mae(core),grad,mae(vel),mae(acc),mae(corner),
                            tooth,mae(cheek),*geom, tooth_v])

    def texture(z,y):
        patch=torch.cat([z[1::3],y[1::3]])[:,[2,1,0],46:132,56:200]
        a=vgg((patch-mean)/std)
        u,v=a.chunk(2)
        return mae(u.float()-v.float())

    @torch.no_grad()
    def evaluate(net,role):
        rows=[]
        for i in ids[role]:
            r,a,y,g=batch(i,False)
            z=render(net,r,a)
            rows.append(metrics(z,y,g))
        return torch.stack(rows).mean(0)*255.

    def values(x):return np.round(x.detach().cpu().numpy().astype(float),5).tolist()
    ck=folder/'feathertalk_256.pth'
    base=make(192)
    net=make(256)
    report=dict(clip=LENGTH,source=BASE.name,split=group,
                windows={k:len(v) for k,v in ids.items()},metrics=LABELS,weights=WEIGHTS,
                units='absolute errors x 255; opening/width/seam relative to face span',
                trained_on='native 24Hz videos with nearest 50Hz acoustic center',
                epochs=[])
    def save_report():
        (folder/'progress.json').write_text(json.dumps(report,indent=2),'utf8')
    if '--export-only' not in sys.argv:
        report.update(v171_val=values(evaluate(base,'val')),initial_val=values(evaluate(net,'val')))
        print('before',report['v171_val'],report['initial_val'],flush=True)
        save_report()
        opt=torch.optim.AdamW([p for p in net.parameters() if p.requires_grad],lr=3.e-5,weight_decay=1.e-4,fused=True)
        best=np.inf;step=0
        # Rotate the start phase on every pass. Most adjacent 9-frame
        # windows have eight identical targets and need not be replayed.
        for epoch,rate in enumerate([3.e-5,1.65e-5,8.e-6],1):
            for g in opt.param_groups:g['lr']=rate
            order=rng.permutation(ids['train'][epoch-1::4])
            for i in order:
                r,a,y,g=batch(i,True)
                opt.zero_grad(set_to_none=True)
                with torch.autocast('cuda',dtype=torch.bfloat16):
                    z=render(net,r,a)
                    feature=texture(z,y)
                score=metrics(z,y,g)
                loss=score@weight+.12*mae(z-y)+.009*feature
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
                opt.step()
                step+=1
                if step%100==1:
                    print('epoch',epoch,'step',step,'loss',round(float(loss.detach()),5),
                          'sec',round(time.time()-t0,1),'MB',round(torch.cuda.max_memory_allocated()/1e6),flush=True)
            scores=evaluate(net,'val')
            score=float(scores@weight)
            report['epochs'].append(dict(epoch=epoch,steps=step,validation=values(scores),weighted=score))
            print('val',epoch,values(scores),score,flush=True)
            if np.isfinite(score) and score<best:
                best=score
                report.update(selected=epoch,best_step=step)
                torch.save(dict(model=net.state_dict(),model_config=visual_model_config(net),epoch=epoch,
                                sequence_length=LENGTH),ck)
            save_report()
        report.update(steps=step,elapsed=round(time.time()-t0,2),peak_gpu_mb=round(torch.cuda.max_memory_allocated()/1e6))
        save_report()
    else:
        report=json.loads((folder/'progress.json').read_text('utf8'))
    net.load_state_dict(load_checkpoint_state(str(ck)))
    report.update(v171_test=values(evaluate(base,'test')),v18_test=values(evaluate(net,'test')))
    print('paired test',report['v171_test'],report['v18_test'],flush=True)
    import onnx,onnxruntime as ort
    net=net.cpu().eval().float()
    x=torch.rand(1,6,SIZE,SIZE);a=torch.randn(1,40,1024)
    file=folder/'feathertalk_256.onnx'
    torch.onnx.export(net,(x,a),str(file),input_names=['input','audio'],output_names=['mouth'],
                      opset_version=17,dynamo=False)
    onnx.checker.check_model(str(file))
    opt=ort.SessionOptions();opt.intra_op_num_threads=2
    sess=ort.InferenceSession(str(file),opt,providers=['CPUExecutionProvider'])
    res=sess.run(None,{'input':x.numpy(),'audio':a.numpy()})[0]
    diff=float(np.max(abs(res-net(x,a).detach().numpy())))
    assert res.shape==(1,3,SIZE,SIZE) and diff<.001
    report.update(onnx_max_abs=diff,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    (folder/'training.json').write_text(json.dumps(report,indent=2),'utf8')
    print('done',report['selected'],report['elapsed'],diff,flush=True)


if __name__=='__main__':main()
