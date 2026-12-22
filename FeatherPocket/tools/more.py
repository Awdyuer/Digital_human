import time,sys,subprocess
from pathlib import Path
p=Path('.offline/feather-host/weights/11.pth')
for i in range(180):
 if p.exists() and p.stat().st_size>65000000:break
 time.sleep(2)
time.sleep(3)
with open('FeatherPocket/build/more.log','w') as f:
 sys.exit(subprocess.call([sys.executable,'-u','FeatherPocket/tools/train_host.py','--resume',str(p),'--epochs','42','--save_every','6'],stdout=f,stderr=f))
