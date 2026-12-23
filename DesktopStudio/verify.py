import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'Windows/app'))
from compose import *
import json
out=ROOT.parent/'作品'
cfg=dict(name='红色运动鞋',out=str(out),text='这双红色运动鞋，配上白色鞋底，看起来很亮眼。Take a closer look.',zh=17,en=0,speed=1.2,tone=1,studio=True,size=100,mix='自然讲解',fps=50,sub=True,audio='')
item=load_image(DEMO)
for a in list(MIX)+list(SINGLE):
 for live in (True,False):
    img=Scene(dict(cfg,mix=a,studio=live),item,6).draw(.18)
    assert img.shape==(1280,720,3)
print('all actions pass',flush=True)
for i in range(2):
 if i:cfg.update(studio=False,mix='经典棚拍',audio=str(voice),fps=30)
 if not i:voice=export(cfg,item,lambda *args:None,lambda:None,True);cfg.update(audio=str(voice))
 p=export(cfg,item,lambda *args:None,lambda:None)
 c=cv.VideoCapture(str(p));print(c.get(5),c.get(7),p,flush=True);assert c.get(5)==cfg['fps']
 shots=[]
 for t in (.2,1.4,3.9,5.3):
    c.set(0,t*1000);shots.append(cv.resize(c.read()[1],(216,384)))
 cv.imwrite(f'review{i}.jpg',np.hstack(shots))
 c.release()

