"""Same reference frames and speech in both models. Pixel metrics at native 192 target."""
from prepare_hd import STUDIO,OUT
SUFFIX='-sharp' if '--sharp' in __import__('sys').argv else ''
import torch
import torch.nn as nn
import torch.nn.functional as F
import json,numpy as np,sys,cv2 as cv
sys.path.insert(0,str(STUDIO.parent/'FeatherTalk'))
from model import load_visual_model
class Detail(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Conv2d(3,24,5,padding=2),nn.ReLU(),nn.Conv2d(24,24,3,padding=1),nn.ReLU(),nn.Conv2d(24,16,3,padding=1),nn.ReLU(),nn.Conv2d(16,12,3,padding=1),nn.PixelShuffle(2))
    def forward(self,x):
        return F.interpolate(x,scale_factor=2,mode='bilinear',align_corners=False)+self.net(x-.5)

@torch.no_grad()
def main():
    torch.set_num_threads(2)
    dev='cuda' if torch.cuda.is_available() else 'cpu'
    old=load_visual_model(str(STUDIO.parent/'lab616/candidate.pth'),dev)
    sr=Detail().eval().to(dev)
    sr.load_state_dict(torch.load(STUDIO/'detail03.pt',map_location=dev,weights_only=True))
    new=load_visual_model(str(OUT/f'feathertalk_192{SUFFIX}.pth'),dev)
    samples=np.load(OUT/'roi.npy',mmap_mode='r')
    code=np.load(OUT/'features.npy')
    pose=np.load(OUT/'pose.npy')
    errors=[[],[]]
    rows=[];indices=[]
    for span in json.loads((OUT/'spans.json').read_text('utf8')):
        if span['role']!='test':continue
        lo,hi=span['lo'],span['hi']
        k=np.arange(lo,hi)
        refs=[]
        for i in range(lo+10,hi-11):
            d=np.abs(pose[k,4]-pose[i,4])+.38*np.abs(pose[k,5]-pose[i,5])
            d[abs(k-i)<12]=np.inf
            refs.append(k[d.argmin()])
        def image(idx):return torch.from_numpy(samples[idx]).to(dev).permute(0,3,1,2).float()/255
        for j in range(0,len(refs),10):
            ref=image(refs[j:j+10]);inds=np.arange(j,j+len(ref))+lo+10
            gt=image(inds)
            audio=torch.from_numpy(code[inds[:,None]+np.arange(-10,10)]).to(dev).reshape(-1,40,1024)
            def patch(im,a,b,c):
                mask=im.clone()
                mask[:,:,a:b,a:c]=0
                return torch.cat([im,mask],1)
            prev=old(patch(F.interpolate(ref,size=144,mode='bilinear',align_corners=False),4,134,139),audio)
            preds=[F.interpolate(sr(prev),size=192,mode='bilinear',align_corners=False),new(patch(ref,5,179,185),audio)]
            for z,y in enumerate(preds):
                diff=(y-gt)[:,:,35:98,42:150]*255.
                def mean(x):return x.abs().mean((1,2,3))
                err=torch.stack([mean(diff),mean(diff[:,:,16:47,18:-18]),(mean(diff.diff(dim=2))+mean(diff.diff(dim=3)))*.5],1)
                errors[z].extend(err.cpu().numpy())
            if j==20 or j==60:
                rows.append(np.hstack([(255*t[0,:,29:103,33:159]).permute(1,2,0).cpu().numpy().clip(0,255).astype('uint8') for t in [*preds,gt]]))
            indices.extend(inds)
    result=dict(held_out=['M04','M17'],frames=len(indices),order=['mouth_L1','inner_L1','gradient_L1'],v14=np.mean(errors[0],0).tolist(),v15=np.mean(errors[1],0).tolist())
    (OUT/f'heldout{SUFFIX}.json').write_text(json.dumps(result,indent=2))
    print(result)
    cv.imwrite(str(OUT/f'heldout{SUFFIX}.jpg'),cv.resize(np.vstack(rows),None,fx=2,fy=2,interpolation=cv.INTER_CUBIC))
if __name__=='__main__':main()
