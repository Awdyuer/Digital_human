from pathlib import Path
import sys,os,shutil
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'FeatherTalk'))
os.environ['TORCH_HOME']=str(root/'.offline/torch-cache')
from data_utils.feather_hubert.feather_hubert import *
import train, functools
torch.set_num_threads(3)
torch.backends.cudnn.allow_tf32=True
base=root/'.offline/host-validation/dataset'
dest=root/'.offline/feather-host'
dest.mkdir(exist_ok=True)
n=766
for sub,ext in [('full_body_img','jpg'),('landmarks','lms')]:
 (dest/sub).mkdir(exist_ok=True)
 for i in range(n):
  p=dest/sub/f'{i}.{ext}'
  if not p.exists():shutil.copyfile(base/sub/p.name,p)
with torch.inference_mode():
 w=read_wav_16k(base/'aud.wav')[640:640+n*640+80]
 h=get_feather_hubert_from_16k_speech(w,load_feather_hubert(root/'FeatherTalk/feather_hubert.pth'))
 print(w.shape,h.shape)
 np.save(dest/'aud_hu.npy',h.numpy().reshape(n,2,1024))
cls=train.TemporalMouthRoiDataset
for name in ['_build_target_masked_and_mouth','_build_reference_at']:
 setattr(cls,name,functools.cache(getattr(cls,name)))
forward=train.train_one_epoch
def mixed(net,*a,**kw):
 net.to(memory_format=torch.channels_last)
 with torch.autocast('cuda',dtype=torch.bfloat16,cache_enabled=False):
  forward(net,*a,**kw)
train.train_one_epoch=mixed
sys.argv=['train','--dataset_dir',str(dest),'--save_dir',str(dest/'weights'),'--epochs','12','--batchsize','12','--num_workers','0','--save_every','2','--see_res','--see_res_dir',str(dest/'samples')]+sys.argv[1:]
train.main()
