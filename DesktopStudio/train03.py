"""Train residual 2x mouth reconstruction on independent XiaoYu action takes."""
import torch,struct,numpy as np,cv2 as cv,random,json
from torch import nn
import torch.nn.functional as F
from pathlib import Path
torch.manual_seed(626);random.seed(626)
device='cuda' if torch.cuda.is_available() else 'cpu'
base=Path('../lab614')
def patches(role):
    samples=[]
    for row in json.loads(Path('../lab616/cuts.json').read_text()):
        if row['role']!=role:continue
        k=row['id'];lm=np.load(base/'qc'/(k+'.npy'))
        cap=cv.VideoCapture(str(base/'raw'/(k+'.mp4')))
        assert (cap.get(3),cap.get(4),cap.get(5))==(768,1344,24)
        begin,end=[round((row[t]-row['lag'])*24/25) for t in ('start','end')]
        cap.set(1,begin)
        for idx in range(begin,end):
            ok,frame=cap.read()
            if not ok or (idx-begin)%2:continue
            x,y,w=lm[idx,:3]
            if not (w>=80 and 64<=x<=704 and 64<=y<=1280):continue
            x,y=round(x),round(y)
            samples.append(frame[y-64:y+64,x-64:x+64].copy())
        cap.release()
    return torch.tensor(np.array(samples),device=device).permute(0,3,1,2).float()/255
class Detail(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Conv2d(3,24,5,padding=2),nn.ReLU(),nn.Conv2d(24,24,3,padding=1),nn.ReLU(),nn.Conv2d(24,16,3,padding=1),nn.ReLU(),nn.Conv2d(16,12,3,padding=1),nn.PixelShuffle(2))
    def forward(self,x):
        return F.interpolate(x,scale_factor=2,mode='bilinear',align_corners=False)+self.net(x-.5)
train=patches('train');test=patches('val')
print(device,len(train),len(test),flush=True)
model=Detail().to(device)
model.load_state_dict(torch.load('detail.pt',weights_only=True))
opt=torch.optim.Adam(model.parameters(),lr=.00035)
def down(x):return F.avg_pool2d(x,2)
@torch.no_grad()
def evaluate():
    low=down(test)
    def psnr(pred):
        err=(pred[:,:,8:-8,8:-8]-test[:,:,8:-8,8:-8]).square().mean()
        return round(float(-10*torch.log10(err)),3)
    return dict(bicubic=psnr(F.interpolate(low,scale_factor=2,mode='bicubic',align_corners=False)),detail=psnr(model(low)))
print("V02",evaluate(),flush=True)
best=evaluate()['detail']
torch.save(model.state_dict(),'detail03.pt')
for step in range(1800):
    if step in (1100,1550):opt.param_groups[0]['lr']*=.35
    y=train[torch.randint(len(train),(16,),device=device)]
    if step%2:y=y.flip(3)
    x=down(y)
    if step%3==0:x=x*.8+F.avg_pool2d(x,3,1,1)*.2
    pred=model(x)
    loss=(pred-y).abs()[:,:,6:-6,6:-6].mean()
    opt.zero_grad();loss.backward();opt.step()
    if step%300==299:
        val=evaluate();print(step,val,flush=True)
        if val['detail']>best:
            best=val['detail'];torch.save(model.state_dict(),'detail03.pt')
            Path('metrics03.json').write_text(json.dumps({**val,'train_frames':len(train),'validation_frames':len(test),'step':step+1}))
model.load_state_dict(torch.load('detail03.pt',weights_only=True))
test=patches('test')
print('V03 held-out',len(test),evaluate(),flush=True)
old=Detail().to(device);old.load_state_dict(torch.load('detail.pt',weights_only=True))
model,old=old,model
print('V02 held-out',evaluate(),flush=True)
model=old.eval().cpu()
torch.onnx.export(model,torch.zeros((1,3,144,144)),'lip_detail03.onnx',input_names=['mouth'],output_names=['fine'],opset_version=17,dynamo=False)
