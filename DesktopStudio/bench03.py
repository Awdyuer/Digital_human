import sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'WindowsV031/app'))
from batch import *
project=projector()
print(project.name)
cfg=dict(name='红色运动鞋',mix='自然讲解',text='鞋子',studio=True,size=100,sub=True,height=1920)
scene=Scene(cfg,load_image(DEMO),10)
for gpu in (None,project):
    scene.gpu=gpu
    times=[]
    for i in range(50):
        t=time.perf_counter()
        scene.draw(i*.02)
        times.append(time.perf_counter()-t)
    print('projection+composite',bool(gpu),round(1000*np.median(times[5:]),2),flush=True)

