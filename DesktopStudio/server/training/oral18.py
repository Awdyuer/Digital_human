"""High-frequency oral detail study on 9-frame clips. No online services."""
import sys,time,hashlib,json
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from sequence18 import OUT, LENGTH, SIZE
from train18 import inputs,Model,load_checkpoint_state,selections

BOX=(slice(52,124),slice(64,192))
CACHE=OUT/'oral_pairs.npz'


@torch.inference_mode()
def prepare():
    torch.set_num_threads(2)
    torch.backends.cudnn.allow_tf32=True
    torch.backends.cuda.matmul.allow_tf32=True
    size=SIZE
    m=Model(image_size=size)
    ck=OUT/'feathertalk_256.pth'
    m.load_state_dict(load_checkpoint_state(str(ck)))
    m=m.eval().to('cuda',memory_format=torch.channels_last)
    refs=np.load(OUT/'roi.npy',mmap_mode='r')
    y=np.load(OUT/'pose.npy')
    center=np.load(OUT/'centers.npy')
    feat=torch.from_numpy(np.load(OUT/'audio.npy')).cuda()
    spans=json.loads((OUT/'spans.json').read_text('utf8'))
    _,ids,anchors=selections(spans,y)
    k=torch.arange(-20,20,device='cuda')[None,:]
    blocks={}
    for group in ['train','val','test']:
        u=[];end=-1
        for i in ids[group]:
            if i>=end:
                u.append(i)
                end=i+LENGTH
        times=np.array(u)[:,None]+np.arange(LENGTH)[None,:]
        xi=np.array([anchors[i][0] for i in u])
        z=[]
        for j in range(0,len(xi),2):
            ref=torch.from_numpy(refs[xi[j:j+2]]).cuda().permute(0,3,1,2).float()/255.
            enc=m.encode_image(inputs(ref,size))
            t=torch.as_tensor(center[times[j:j+2].ravel()],device='cuda')
            audio=feat[t[:,None]+k]
            out=m.decode_features(*(e.repeat_interleave(LENGTH,dim=0) for e in enc),audio)
            z.append((out[:,:,BOX[0],BOX[1]]*255.+.5).byte().cpu().numpy())
        blocks[group+'_ids']=times
        blocks[group]=np.concatenate(z).reshape(len(u),LENGTH,3,72,128)
        print(group,len(u),'clips',flush=True)
    blocks['source']=hashlib.sha256(ck.read_bytes()).hexdigest()
    np.savez(CACHE,**blocks)


if __name__=='__main__' and '--prepare' in sys.argv:prepare()


def blur(x,ks=5):
    return F.avg_pool2d(x,ks,1,ks//2,count_include_pad=False)


def luma(x):
    return .25*x[:,2:]+.6*x[:,1:2]+.15*x[:,:1]


def inside(x):
    # Confidence in exposed enamel is intentionally conservative.
    v=x[:,1:2]
    chroma=x[:,2:]-v
    return ((v-.27)*6.0).clamp(0,1)*((.19-chroma)*9.).clamp(0,1)


class Oral(nn.Module):
    """Predict bounded luma detail. Neither the colour nor the lip shape is replaced."""
    def __init__(self):
        super().__init__()
        self.down=nn.Sequential(nn.Conv2d(3,24,5,2,2),nn.SiLU())
        self.pos=nn.Parameter(.018*torch.randn(1,6,18,32))
        self.fuse=nn.Sequential(nn.Conv2d(30,32,3,1,1),nn.SiLU(),
                                nn.Conv2d(32,32,3,1,2,dilation=2),nn.SiLU(),
                                nn.Conv2d(32,20,3,1,1),nn.SiLU(),
                                nn.Conv2d(20,8,3,1,1))
        self.up=nn.Sequential(nn.Conv2d(11,12,3,1,1),nn.SiLU(),nn.Conv2d(12,1,3,1,1))
        y,x=torch.meshgrid(torch.arange(72),torch.arange(128),indexing='ij')
        g=(2.-((x-63.5)/44.)**2-((y-35.)/22.)**2).clamp(0,1)
        self.register_buffer('area',g[None,None])

    def forward(self,patch):
        x=(patch-.5)*4.
        down=self.down(x)
        p=F.interpolate(self.pos,scale_factor=2.,mode='bilinear',align_corners=False)
        detail=self.fuse(torch.cat([down,p.expand(patch.shape[0],-1,-1,-1)],1))
        f=F.interpolate(detail,scale_factor=2.,mode='bilinear',align_corners=False)
        lum=self.up(torch.cat([f,x],1)).float()
        delta=torch.tanh(lum-blur(lum,7))*.106
        return delta*(.24+.76*blur(inside(patch),3))*self.area


class Enamel(Oral):
    """Discard broad tonal changes, especially across the upper lip."""
    def forward(self,patch):
        x=super().forward(patch)
        high=x-.84*F.avg_pool2d(x,(1,9),1,(0,4),count_include_pad=False)
        return (.088*torch.tanh(high/.088))*(.08+.92*inside(patch))


def weak(x,sigma):
    xf=torch.arange(-7,8,device=x.device,dtype=x.dtype)/sigma
    k=torch.softmax(-.5*xf**2,0)
    t=F.conv2d(x,k.view(1,1,1,15).repeat(3,1,1,1),padding=(0,7),groups=3)
    k=torch.softmax(-.5*(xf*1.36)**2,0)
    return F.conv2d(t,k.view(1,1,15,1).repeat(3,1,1,1),padding=(7,0),groups=3)


def fit():
    torch.set_num_threads(3)
    torch.manual_seed(1829)
    rng=np.random.default_rng(1829)
    torch.backends.cudnn.allow_tf32=True
    torch.backends.cuda.matmul.allow_tf32=True
    t0=time.time()
    refine='--horizontal' in sys.argv
    name='enamel' if refine else 'oral_detail'
    ck=OUT/(name+'.pth')
    d=np.load(CACHE)
    assert str(d['source'])==hashlib.sha256((OUT/'feathertalk_256.pth').read_bytes()).hexdigest()
    ref=np.load(OUT/'roi.npy',mmap_mode='r')
    def data(g):
        x=d[g].reshape(-1,3,72,128)
        ids=d[g+'_ids']
        assert np.all(np.diff(ids,axis=1)==1) and np.unique(ids).size==ids.size
        y=ref[ids.ravel(),BOX[0],BOX[1]].transpose(0,3,1,2)
        return [torch.from_numpy(z).cuda().float()/255 for z in [x,y]]
    model=(Enamel() if refine else Oral()).to('cuda',memory_format=torch.channels_last)
    if refine:
        model.load_state_dict(torch.load(OUT/'oral_detail.pth',map_location='cuda',weights_only=True))
    x,y=data('train')
    val=data('val')
    def flat_abs(z):return z.abs().mean()
    def high(z):return z-blur(z,7)
    def energy(z):
        a=(z[:,:,:,2:]-z[:,:,:,:-2]).abs()
        return F.avg_pool2d(a,8,4)
    def clean_loss(z,y):
        e=z-luma(y)
        target=inside(y)
        return (flat_abs(high(e)*(1.+3.*target))+.48*flat_abs(e*(1.+target))
                +.4*flat_abs(e.diff(dim=3))+.26*flat_abs(e.diff(dim=2)))
    def quality(z,x,y):
        # Pixel closeness, change over time, and exposure-weighted horizontal
        # contrast in the central tooth region. Do not compare unrelated clips.
        def center(t):return t[:,:,19:53,20:108]
        mouth=inside(x)[:,:,19:53,20:108]
        ref=inside(y)[:,:,19:53,20:108]
        def relief(b,m):
            return (center(b).diff(dim=3).abs()*m[:,:,:,1:]).sum()/(m[:,:,:,1:].sum()+1.e-5)
        e=center(z-luma(y))
        vel=e.reshape(-1,LENGTH,*e.shape[1:]).diff(dim=1)
        return torch.stack([flat_abs(e),flat_abs(vel),relief(z,mouth),relief(luma(y),ref)])
    @torch.no_grad()
    def check(data,enable=True,save=False):
        model.eval()
        m=[];src=[]
        for a,b in zip(data[0].split(36),data[1].split(36)):
            weakref=weak(b,2.25)
            pred=luma(weakref)+(model(weakref) if enable else 0.)
            err=clean_loss(pred,b)
            shift=model(a) if enable else 0.
            z=luma(a)+shift
            m.append(torch.cat([err[None],quality(z,a,b)]))
            if save:src.append((a+shift).clamp(0.,1.).cpu())
        if save:
            np.save(OUT/('enamel_val.npy' if refine else 'detail_val.npy'),
                    (torch.cat(src).permute(0,2,3,1)*255.+.5).byte().numpy())
        model.train()
        return np.round(torch.stack(m).mean(0).cpu().numpy().astype(float)*255,5).tolist()
    before=check(val,False)
    assert np.isfinite(before).all()
    print('baseline',before,flush=True)
    steps=1440 if refine else 2160
    opt=torch.optim.AdamW(model.parameters(),lr=.0018,fused=True)
    sched=torch.optim.lr_scheduler.OneCycleLR(opt,max_lr=.0008 if refine else .0018,total_steps=steps,pct_start=.1)
    history=[];best=1.e5
    if refine:
        # The unmodified checkpoint with the same output filter also competes.
        v=check(val)
        print('initial filter',v,flush=True)
        best=.18*v[0]+v[1]+.85*v[2]+2.2*abs(v[4]-v[3])
        selected=0
        torch.save(model.state_dict(),ck)
    for step in range(1,steps+1):
        # Every group is consecutive and shares its flip, blur and illumination.
        ids=torch.randint(len(y)//LENGTH,(3,1),device='cuda')*LENGTH+torch.arange(LENGTH,device='cuda')
        i=ids.ravel()
        a=x[i];b=y[i]
        if rng.uniform()<.5:a=a.flip(3);b=b.flip(3)
        stain=torch.randn(1,3,1,1,device='cuda')*.011+torch.randn(1,device='cuda')*.021
        a=a+stain;b=b+stain
        soft=weak(b,float(rng.uniform(1.1,3.6)))
        soft=soft+.002*torch.randn_like(soft)
        if step%3==0:
            soft=F.interpolate(F.interpolate(soft,(47,83),mode='area'),(72,128),mode='bilinear',align_corners=False)
        with torch.autocast('cuda',dtype=torch.bfloat16):
            d0,d1=model(torch.cat([soft,a]).contiguous(memory_format=torch.channels_last)).chunk(2)
        z=luma(a)+d1
        exact=clean_loss(luma(soft)+d0,b)
        target=luma(b)
        # Paired real decoder frames provide weak supervision only. The
        # synthetic blur task above has exact pixel registration.
        match=blur(inside(a)*inside(b),5)
        rough=flat_abs((high(z)-high(target))*(1.+match))
        contrast=flat_abs(energy(z)-energy(target))
        velocity=flat_abs(d1.reshape(-1,LENGTH,1,72,128).diff(dim=1))
        loss=exact+.44*rough+.44*contrast+.17*velocity+.17*flat_abs(blur(d1,9))
        if refine:
            # Supervise horizontal variation only inside a visible cavity.
            # Do not ask the network to draw teeth on a sealed mouth.
            def texture(u):
                return u-F.avg_pool2d(u,(1,9),1,(0,4),count_include_pad=False)
            def stripes(u):
                return F.avg_pool2d(texture(u).abs(),(6,10),(3,5))
            synth=flat_abs(texture(luma(soft)+d0-target)*inside(b))
            pair=flat_abs(texture(z-target)*match)
            contrast=flat_abs(stripes(z*match)-stripes(target*match))
            loss=.38*loss+6.*synth+1.9*pair+4.5*contrast+.25*velocity
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),.6,error_if_nonfinite=True)
        opt.step()
        sched.step()
        if step%180==0:
            values=check(val)
            assert np.isfinite(values).all()
            obj=values[0]+.55*values[1]+.45*values[2]+.48*abs(values[4]-values[3])
            if refine:
                obj=.18*values[0]+values[1]+.85*values[2]+2.2*abs(values[4]-values[3])
                if values[1]>before[1]*1.015 or values[2]>before[2]*1.015:obj+=5.
            history.append([step,values])
            if obj<best:
                best=obj;selected=step
                torch.save(model.state_dict(),ck)
            print(step,values,round(time.time()-t0,1),flush=True)
    model.load_state_dict(torch.load(ck,map_location='cuda',weights_only=True))
    final=check(val,True,True)
    print('selected',selected,final,flush=True)
    test=data('test')
    report=dict(keys=['deblur','inner_luma','motion','enamel_contrast','source_contrast'],
                selected=selected,baseline=before,val=final,history=history,
                test_before=check(test,False),test=check(test),time=round(time.time()-t0,2))
    model=model.float().eval().cpu()
    dst=OUT/(name+'.onnx')
    t=torch.rand(1,3,72,128)
    torch.onnx.export(model,(t,),str(dst),input_names=['patch'],output_names=['luma'],
                      opset_version=17,dynamo=False)
    import onnxruntime as ort
    sess=ort.InferenceSession(str(dst),providers=['CPUExecutionProvider'])
    error=abs(sess.run(None,{'patch':t.numpy()})[0]-model(t).detach().numpy()).max()
    assert error<.0002
    report.update(sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),error=float(error))
    (OUT/('enamel.json' if refine else 'oral.json')).write_text(json.dumps(report,indent=2),'utf8')
    print(report['test_before'],report['test'],report['error'],flush=True)


if __name__=='__main__' and '--fit' in sys.argv:fit()
