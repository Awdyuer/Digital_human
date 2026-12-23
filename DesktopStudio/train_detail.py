"""Train residual 2x mouth reconstruction on independent XiaoYu action takes."""
import torch,struct,numpy as np,cv2 as cv,random,json
from torch import nn
import torch.nn.functional as F
from pathlib import Path
torch.manual_seed(626);random.seed(626)
device='cuda' if torch.cuda.is_available() else 'cpu'
def patches(actions):
    samples=[]
    for a in actions:
        with open(f'../FeatherPocket/V0626/assets/action{a}.bin','rb') as f:
            for i in range(240):
                n,x,y,w,mx,my=struct.unpack('>6i',f.read(24));jpg=f.read(n)
                if i%3 or w<175:continue
                im=cv.imdecode(np.frombuffer(jpg,np.uint8),1)
                crop=im[my-64:my+64,mx-64:mx+64]
                samples.append(crop)
    return torch.tensor(np.array(samples),device=device).permute(0,3,1,2).float()/255
class Detail(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Conv2d(3,24,5,padding=2),nn.ReLU(),nn.Conv2d(24,24,3,padding=1),nn.ReLU(),nn.Conv2d(24,16,3,padding=1),nn.ReLU(),nn.Conv2d(16,12,3,padding=1),nn.PixelShuffle(2))
    def forward(self,x):
        return F.interpolate(x,scale_factor=2,mode='bilinear',align_corners=False)+self.net(x-.5)
train=patches([11,12,13,14,15,17,18]);test=patches([16])
print(device,len(train),len(test),flush=True)
model=Detail().to(device)
opt=torch.optim.Adam(model.parameters(),lr=.0015)
def down(x):return F.avg_pool2d(x,2)
@torch.no_grad()
def evaluate():
    low=down(test)
    def psnr(pred):
        err=(pred[:,:,8:-8,8:-8]-test[:,:,8:-8,8:-8]).square().mean()
        return round(float(-10*torch.log10(err)),3)
    return dict(bicubic=psnr(F.interpolate(low,scale_factor=2,mode='bicubic',align_corners=False)),detail=psnr(model(low)))
best=0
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
            best=val['detail'];torch.save(model.state_dict(),'detail.pt')
            Path('metrics.json').write_text(json.dumps({**val,'train_frames':len(train),'validation_frames':len(test),'step':step+1}))
model.load_state_dict(torch.load('detail.pt',weights_only=True))
model.eval().cpu()
torch.onnx.export(model,torch.zeros((1,3,144,144)),'lip_detail.onnx',input_names=['mouth'],output_names=['fine'],opset_version=17,dynamo=False)
