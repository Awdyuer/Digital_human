"""Fine-tune a native 192px audio-driven FeatherTalk network on held-apart takes."""
import sys,json,time,os
from prepare_hd import OUT,STUDIO,SIZE
sys.path.insert(0,str(STUDIO.parent/'FeatherTalk'))
import torch
import torch.nn.functional as F
import numpy as np
from model import Model,load_checkpoint_state,visual_model_config

torch.set_num_threads(3)
torch.manual_seed(1507)
rng=np.random.default_rng(1507)
torch.backends.cudnn.allow_tf32=True
torch.backends.cuda.matmul.allow_tf32=True
dev='cuda'
print(torch.cuda.get_device_name(0),flush=True)
spans=json.loads((OUT/'spans.json').read_text())
pose=np.load(OUT/'pose.npy')
frames=torch.from_numpy(np.load(OUT/'roi.npy')).permute(0,3,1,2).to(dev)
sounds=torch.from_numpy(np.load(OUT/'features.npy')).to(dev)
ids={'train':[],'val':[],'test':[]}
refs={}
for seg in spans:
    lo,hi=seg['lo'],seg['hi']
    k=np.arange(lo,hi)
    for i in range(lo+10,hi-11):
        # Restrict reference frames to this shot and exclude adjacent frames.
        d=np.abs(pose[k,4]-pose[i,4])+.38*np.abs(pose[k,5]-pose[i,5])
        d[abs(k-i)<12]=np.inf
        top=k[d.argsort()[:14]]
        if not np.isfinite(d[top[-1]-lo]):continue
        refs[i]=top
        ids[seg['role']].append(i)
print({r:len(x) for r,x in ids.items()})
delta=torch.arange(-10,10,device=dev)
def batch(idx,training=False):
    a=torch.as_tensor(idx,dtype=torch.long,device=dev)
    r=torch.as_tensor([refs[i][rng.integers(14) if training else 0] for i in idx],device=dev)
    if training:
        a=torch.stack((a,a+1),1).flatten()
        r=r.repeat_interleave(2)
    real=frames[a].float()/255
    ref=frames[r].float()/255
    if training and rng.random()<.5:real=real.flip(3);ref=ref.flip(3)
    masked=ref.clone()
    masked[:,:,5:179,5:185]=0
    inp=torch.cat((ref,masked),1).contiguous(memory_format=torch.channels_last)
    sound=sounds[a[:,None]+delta[None]].reshape(-1,40,1024)
    return inp,sound,real

def net192():
    net=Model(image_size=192)
    net.load_state_dict(load_checkpoint_state(str(STUDIO.parent/'lab616/candidate.pth')))
    return net.to(device=dev,memory_format=torch.channels_last)

def mouth(y):return y[:,:,35:98,42:150]
def grad(x):return torch.cat((x[:,:,1:,:-1]-x[:,:,:-1,:-1],x[:,:,:-1,1:]-x[:,:,:-1,:-1]),1)
def err(x,y):return (x-y).abs().mean()
def trainloss(pred,real):
    x,y=mouth(pred),mouth(real)
    return (err(pred,real)*.27+err(x,y)+.7*err(grad(x),grad(y))+
            .5*err(x[1::2]-x[::2],y[1::2]-y[::2])+
            .42*err(x[:,:,16:47,18:-18],y[:,:,16:47,18:-18]))
@torch.no_grad()
def evaluate(net,role):
    net.eval()
    stats=[]
    for i in range(0,len(ids[role]),10):
        x,a,y=batch(ids[role][i:i+10])
        with torch.autocast('cuda',dtype=torch.bfloat16):
            out=net(x,a).float()
        x,y=mouth(out),mouth(y)
        stats.append(torch.stack([err(x,y),err(grad(x),grad(y)),err(x[:,:,16:47,18:-18],y[:,:,16:47,18:-18])])*len(x))
    return (torch.stack(stats).sum(0)*255/len(ids[role])).cpu().numpy().round(4).tolist()

def deploy(net):
    import onnx,onnxruntime as ort
    net=net.cpu().eval().float()
    x=torch.rand(1,6,192,192);a=torch.randn(1,40,1024)
    onnxpath=OUT/'feathertalk_192.onnx'
    torch.onnx.export(net,(x,a),str(onnxpath),input_names=['input','audio'],output_names=['mouth'],opset_version=17,dynamo=False)
    onnx.checker.check_model(str(onnxpath))
    opt=ort.SessionOptions();opt.intra_op_num_threads=2
    session=ort.InferenceSession(str(onnxpath),opt,providers=['CPUExecutionProvider'])
    res=session.run(None,{'input':x.numpy(),'audio':a.numpy()})[0]
    assert res.shape==(1,3,192,192)
    diff=np.max(abs(res-net(x,a).detach().numpy()))
    assert diff<.001,diff
    return float(diff)

if __name__=='__main__':
    net=net192()
    best=1e6
    if '--export-only' not in sys.argv:
        start=time.time()
        for p in net.audio_model.parameters():p.requires_grad=False
        # Keep the pretrained speech frontend, train visual layers and audio/visual fusion.
        opt=torch.optim.AdamW([p for p in net.parameters() if p.requires_grad],lr=4e-5,weight_decay=1e-4,fused=True)
        stats={'frames':{role:sum(r['hi']-r['lo'] for r in spans if r['role']==role) for role in ids},
               'pairs':{role:len(ids[role]) for role in ids},'metrics':['mouth L1','gradient L1','inner L1'],
               'initial192':evaluate(net,'val'),'epochs':[]}
        print('initial',stats,flush=True)
        for epoch,lr in enumerate([4e-5,2e-5,9e-6],1):
            net.train();net.audio_model.eval()
            for group in opt.param_groups:group['lr']=lr
            idx=np.array(ids['train'])
            extra=idx[(abs(pose[idx,4])>.145)|(pose[idx,3]<.031)]
            idx=np.concatenate([idx,extra[::2]])
            rng.shuffle(idx)
            for j in range(0,len(idx)-4,5):
                x,a,y=batch(idx[j:j+5],True)
                opt.zero_grad(set_to_none=True)
                with torch.autocast('cuda',dtype=torch.bfloat16):
                    pred=net(x,a)
                loss=trainloss(pred.float(),y)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
                opt.step()
                if j%500==0:print(epoch,j,len(idx),float(loss.detach()),round(time.time()-start,2),'s',flush=True)
            scores=evaluate(net,'val');stats['epochs'].append(scores)
            print('validation',epoch,scores,flush=True)
            score=scores[0]+scores[1]*.7+scores[2]*.42
            if score<best:
                best=score
                stats['best']=epoch
                torch.save(dict(model=net.state_dict(),model_config=visual_model_config(net),epoch=epoch),OUT/'feathertalk_192.pth')
            (OUT/'training.json').write_text(json.dumps(stats,indent=2))
    else:stats=json.loads((OUT/'training.json').read_text())
    net.load_state_dict(load_checkpoint_state(str(OUT/'feathertalk_192.pth')))
    stats['test']=evaluate(net,'test')
    print('held out',stats['test'],flush=True)
    stats['onnx_max_abs']=deploy(net)
    (OUT/'training.json').write_text(json.dumps(stats,indent=2))
    print('exported',stats,flush=True)
    
