"""Fine-tune the 256 decoder on native, pose-balanced 11-frame sequences.

The detector provides sparse losses, never an input to the visual network.
Frozen audio/identity encoders, target-independent references and disjoint
video splits allow direct comparison to the shipping 1.9 checkpoint.
"""
import hashlib
import json
import time
import sys
import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.checkpoint import checkpoint
from geometry20 import (BASE,OUT,FLIP,LENGTH,sequences,balanced,accept_calibration,
                        accept_contact,contact_score)
from detector20 import Detector,tile
from meter18 import Meter,tile as meter_tile

SOURCE=BASE/'feathertalk_256.pth'
CONTACT='--contact' in sys.argv
REFINE='--refine' in sys.argv or CONTACT
DEST=OUT/'contact' if CONTACT else (OUT/'calibration' if REFINE else OUT)
CHECKPOINT=DEST/'feathertalk_256.pth'
LABELS=['lips','core','gradient','velocity','acceleration','cheek','enamel','cupid',
        'corners','asymmetry','inner','shape_velocity','width','aperture']
WEIGHTS=[1.,.53,.83,.52,.26,.27,.38,1.18,.65,.43,.52,.43,.18,.37]
if CONTACT:
    LABELS+=['inner_gap','gap_speed','seal_error']
    WEIGHTS+=[0.,0.,0.]


def save(d,name):
    (DEST/name).write_text(json.dumps(d,indent=2,allow_nan=False),'utf8')


def build():
    from train18 import Model,load_checkpoint_state
    m=Model(image_size=256)
    m.load_state_dict(load_checkpoint_state(str(SOURCE)))
    m=m.eval().to('cuda',memory_format=torch.channels_last)
    for name,w in m.named_parameters():
        w.requires_grad_(name.startswith(('spatial_x3','spatial_x4','spatial_x5','up1','up2',
                                         'up3','up4','outc','fuse_conv','audio_to_x5')))
    return m


def decode_sequence(m,enc,audio,limit):
    """Bound decoder activations without splitting temporal losses or the reference."""
    def forward(block,*features):
        return m.decode_features(*(v.expand(len(block),*v.shape[1:]) for v in features),block).float()
    if limit>=len(audio):return forward(audio,*enc)
    chunks=[]
    for block in audio.split(limit):
        if torch.is_grad_enabled():
            chunks.append(checkpoint(forward,block,*enc,use_reentrant=False))
        else:chunks.append(forward(block,*enc))
    return torch.cat(chunks)


def render(m,ref,audio):
    from train18 import inputs
    enc=m.encode_image(inputs(ref,256))
    return decode_sequence(m,enc,audio,6 if CONTACT else len(audio))


def per_frame(e):
    return e.abs().flatten(1).mean(1)


def residuals(z,y,target,g,det,meter):
    e=z-y
    lip=e[:,:,44:134,55:201]
    core=e[:,:,68:110,80:176]
    vel=lip.diff(dim=0)
    grad=(per_frame(lip.diff(dim=2))+per_frame(lip.diff(dim=3)))*.5
    def temporal(v):
        return F.pad(per_frame(v),(LENGTH-len(v),0))
    # Preserve frequency and shape of emitted lip movement. Avoid hard
    # thresholding white teeth in highlights outside the oral cavity.
    oral=y[:,:,68:110,80:176]
    pale=((.19-oral[:,2]+oral[:,1])*9).clamp(0,1)
    enamel=((oral.mean(1)-.33)*6).clamp(0,1)*pale*((g[:,0,None,None]-.009)*43).clamp(0,1)
    teeth=per_frame(core*enamel[:,None])/(enamel.mean((1,2))+.1)
    lm=det(tile(z))
    err=lm-target
    cusp=err[:,4:7,0].mean(1)
    mid=err[:,[0,10],0].mean(1)
    measure=meter(meter_tile(z))
    coordinates=err[:,[0,4,5,6,10,15,25,35]]
    metrics=torch.stack([per_frame(lip),per_frame(core),grad,temporal(vel),temporal(vel.diff(dim=0)),
         per_frame(e[:,:,35:196,20:236]),teeth,cusp.abs(),per_frame(err[:,[0,10]]),
         abs(cusp-mid),per_frame(err[:,20:]),temporal(coordinates.diff(dim=0)),
         abs(measure[:,1]-g[:,1]),abs(measure[:,0]-g[:,0])],1)
    if CONTACT:
        # Direct inner contour distances complement the learned mouth meter.
        # Use a narrow band around the midpoint, with velocity inside each
        # shot and additional attention at the last millimetres of closure.
        def distance(p):
            return (p[:,[36,35,34],1]-p[:,24:27,1])@p.new_tensor([.16,.68,.16])
        true=distance(target)
        gap=distance(lm)-true
        near=(1.-true.clamp(0,.035)/.035).square()
        metrics=torch.cat([metrics,torch.stack([
            gap.abs(),temporal(gap.diff()[:,None]),gap.abs()*near],1)],1)
    return metrics


def export(net):
    import onnx
    import onnxruntime as ort
    net=net.cpu().eval().float()
    x=torch.rand(1,6,256,256)
    a=torch.randn(1,40,1024)
    path=DEST/'feathertalk_256.onnx'
    torch.onnx.export(net,(x,a),str(path),input_names=['input','audio'],output_names=['mouth'],
                      opset_version=17,dynamo=False)
    onnx.checker.check_model(str(path))
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=2
    sess=ort.InferenceSession(str(path),opt,providers=['CPUExecutionProvider'])
    res=sess.run(None,{'input':x.numpy(),'audio':a.numpy()})[0]
    delta=float(np.max(abs(res-net(x,a).detach().numpy())))
    if not (res.shape==(1,3,256,256) and delta<.001):
        raise ValueError('bad 256 export')
    return delta,hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    from train18 import vgg_features,load_checkpoint_state,visual_model_config
    DEST.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    torch.manual_seed(2002)
    rng=np.random.default_rng(2002)
    torch.set_num_threads(3)
    torch.backends.cudnn.allow_tf32=True
    torch.backends.cuda.matmul.allow_tf32=True
    poses=np.load(BASE/'pose.npy')
    spans=json.loads((BASE/'spans.json').read_bytes())
    roles,refs=sequences(spans,poses)
    print('device',torch.cuda.get_device_name(),'windows',{k:len(v) for k,v in roles.items()},flush=True)
    frames=torch.from_numpy(np.load(BASE/'roi.npy',mmap_mode='c')).permute(0,3,1,2)
    lm=torch.from_numpy(np.load(OUT/'landmarks.npy')[:,:40,:2]).cuda()
    geometry=torch.from_numpy(poses[:,[1,2,7]]).cuda()
    centers=torch.from_numpy(np.load(BASE/'centers.npy')).cuda()
    speech=torch.from_numpy(np.load(BASE/'audio.npy')).cuda()
    offsets=torch.arange(-20,20,device='cuda')
    det=Detector().cuda()
    det.load_state_dict(torch.load(OUT/'lip_points.pth',map_location='cuda',weights_only=True))
    det=det.eval().requires_grad_(False)
    meter=Meter().cuda()
    meter.load_state_dict(torch.load(BASE/'mouth_meter.pth',map_location='cuda',weights_only=True))
    meter=meter.eval().requires_grad_(False)
    vgg=vgg_features()
    mean=torch.tensor([.485,.456,.406],device='cuda')[None,:,None,None]
    std=torch.tensor([.229,.224,.225],device='cuda')[None,:,None,None]
    weights=torch.tensor(WEIGHTS,device='cuda')
    if REFINE:
        # Keep the same validation score. Only the optimiser emphasises
        # fast contact/release and errors in the size of the opening.
        weights[-1]=1.48
        weights[3:5]*=1.5
        weights[11]*=1.7
    if CONTACT:
        weights[13:]=weights.new_tensor([1.3,1.08,.65,.88])

    def batch(i,train):
        k=slice(i,i+LENGTH)
        index=refs[i][rng.integers(4) if train else 0]
        ref=frames[index:index+1].cuda().float()/255.
        y=frames[k].cuda().float()/255.
        labels=lm[k]
        if train:
            if rng.random()<.5:
                ref=ref.flip(3)
                y=y.flip(3)
                labels=labels[:,FLIP]*lm.new_tensor([-1.,1.])
            if rng.random()<.53:
                dim=int(rng.integers(100,211))
                ref=F.interpolate(F.interpolate(ref,dim,mode='area'),256,mode='bilinear',align_corners=False)
            # The action JPEG and the identity anchor can have different
            # camera gains. Never include a frame from the ground truth window.
            ref=ref+torch.randn((1,3,1,1),device='cuda')*.007
        a=speech[centers[k,None]+offsets]
        return ref,a,y,labels,geometry[k]

    def texture(z,y):
        both=torch.cat([z[1::3],y[1::3]])[:,[2,1,0],46:132,56:200]
        pred,true=vgg((both-mean)/std).chunk(2)
        return (pred.float()-true.float()).abs().mean()

    @torch.no_grad()
    def evaluate(net,role):
        rows=[];yaw=[]
        for i in roles[role]:
            ref,a,y,target,g=batch(i,False)
            z=render(net,ref,a)
            rows.append(residuals(z,y,target,g,det,meter))
            yaw.extend(poses[i:i+LENGTH,3])
        values=torch.cat(rows).cpu().numpy()
        mask=np.abs(yaw)>.047
        report={}
        for label,ix in [('front',~mask),('side',mask),('all',np.ones(len(mask),bool))]:
            if not ix.any():raise ValueError(f'{role} has no {label} samples')
            mean=values[ix].mean(0)
            report[label]={'n':int(ix.sum()),'weighted':float(mean@WEIGHTS)}
            for j,key in enumerate(LABELS):
                report[label][key]=round(float(mean[j])*(255 if j<7 else 220),5)
        report['score']=.58*report['front']['weighted']+.42*report['side']['weighted']
        return report

    def summary(report):
        return ' | '.join(f"{k}: "+str([report[k][m] for m in ('lips','cupid','corners','asymmetry','aperture')])
                          for k in ['front','side'])+' score '+str(round(report['score'],6))
    net=build()
    parent=(OUT/'calibration' if CONTACT else OUT)/'feathertalk_256.pth'
    if REFINE:
        net.load_state_dict(load_checkpoint_state(str(parent)))
    report=dict(clip=LENGTH,split={s['id']:s['role'] for s in spans},
                source=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                windows={k:len(v) for k,v in roles.items()},epochs=[],selected=0,
                units='appearance x255, landmark distances normalized to 220 px face width',
                metrics=LABELS,weights=WEIGHTS)
    if REFINE:
        report.update(parent=hashlib.sha256(parent.read_bytes()).hexdigest(),
                      calibration=True,contact=CONTACT,optimiser_weights=weights.tolist())
    def criterion(q):
        if CONTACT:return contact_score(q)
        return q['score']+(.0018*(q['front']['aperture']+q['side']['aperture']) if REFINE else 0.)
    if '--export-only' not in sys.argv:
        resume=DEST/'resume.pth'
        if '--resume' in sys.argv and not CONTACT:raise ValueError('Use --resume with --contact')
        if '--resume' in sys.argv:
            saved=torch.load(resume,map_location='cpu',weights_only=True)
            initial_report=saved['report']
            for k in ('parent','source','clip','windows','optimiser_weights','split'):
                if initial_report[k]!=report[k]:raise ValueError('Resume mismatch: '+k)
            report=initial_report
            net.load_state_dict(saved['model'])
            start-=report['elapsed']
            print('resuming',report['steps'],flush=True)
        else:
            initial=evaluate(net,'val')
            report.update(initial_val=initial)
            print('initial',summary(initial),flush=True)
            save(report,'progress.json')
        initial=report['initial_val']
        best=criterion(report.get('selected_val',initial))
        opt=torch.optim.AdamW([p for p in net.parameters() if p.requires_grad],
                               lr=1.6e-5,weight_decay=1.e-4,fused=True)
        if '--resume' in sys.argv:
            opt.load_state_dict(saved['optimiser'])
            rng.bit_generator.state=saved['rng']
            torch.set_rng_state(saved['torch_rng'])
            torch.cuda.set_rng_state(saved['cuda_rng'])
            del saved
        step=report.get('steps',0)
        rates=[3.0e-6,2.7e-6,2.1e-6,1.6e-6] if REFINE else [1.6e-5,1.05e-5,6.e-6,3.e-6]
        if CONTACT:rates=[2.3e-6,2.1e-6,1.75e-6,1.55e-6,1.25e-6]
        for epoch,rate in enumerate(rates,1):
            if epoch<=len(report['epochs']):continue
            for group in opt.param_groups:group['lr']=rate
            order=balanced(roles['train'],poses,epoch-1+4*int(REFINE)+4*int(CONTACT),rng)
            if CONTACT:order=order[:360]
            elif REFINE:order=order[:320]
            for i in order:
                ref,a,y,target,g=batch(i,True)
                opt.zero_grad(set_to_none=True)
                with torch.autocast('cuda',dtype=torch.bfloat16):
                    z=render(net,ref,a)
                    tex=texture(z,y)
                scores=residuals(z,y,target,g,det,meter)
                loss=scores.mean(0)@weights+.095*(z-y).abs().mean()+.010*tex
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
                opt.step()
                step+=1
                if step%100==1:
                    print(epoch,step,round(float(loss.detach()),5),
                          round(time.monotonic()-start,1),'s',
                          round(torch.cuda.max_memory_allocated()/1e6),'MB',flush=True)
            val=evaluate(net,'val')
            side=int((abs(poses[order+LENGTH//2,3])>.047).sum())
            report['epochs'].append(dict(epoch=epoch,steps=step,side=side,count=len(order),val=val))
            print('validation',epoch,summary(val),flush=True)
            eligible=accept_contact(val,initial) if CONTACT else (not REFINE or accept_calibration(val,initial))
            if criterion(val)<best and eligible:
                best=criterion(val)
                report.update(selected=epoch,selected_val=val,best_step=step)
                torch.save(dict(model=net.state_dict(),model_config=visual_model_config(net),
                                epoch=epoch,sequence_length=LENGTH),CHECKPOINT)
            report.update(steps=step,elapsed=round(time.monotonic()-start,1),
                          peak_gpu_mb=round(torch.cuda.max_memory_allocated()/1e6))
            if CONTACT:
                pending=resume.with_suffix('.part')
                torch.save(dict(report=report,model=net.state_dict(),optimiser=opt.state_dict(),
                                rng=rng.bit_generator.state,torch_rng=torch.get_rng_state(),
                                cuda_rng=torch.cuda.get_rng_state()),pending)
                pending.replace(resume)
            save(report,'progress.json')
    else:
        report=json.loads((DEST/'progress.json').read_bytes())
    if REFINE and not report['selected']:
        print('No calibration passed the validation gate. Keep the original V2 weights.')
        return
    if not report['selected']:raise ValueError('V2 weights did not improve validation')
    # No hold-out material involved in fitting or selecting an epoch.
    net.load_state_dict(load_checkpoint_state(str(SOURCE)))
    report['initial_test']=evaluate(net,'test')
    net.load_state_dict(load_checkpoint_state(str(CHECKPOINT)))
    report['test']=evaluate(net,'test')
    print('before',summary(report['initial_test']),'after',summary(report['test']),flush=True)
    report['onnx_max_abs'],report['sha256']=export(net)
    save(report,'training.json')
    print('selected',report['selected'],'onnx',report['onnx_max_abs'],flush=True)


if __name__=='__main__':main()
