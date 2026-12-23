from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'WindowsV02/app'))
from compose import *
import statistics
pcm=np.frombuffer(subprocess.check_output([str(FF),'-v','error','-i',str(next((ROOT.parent/'作品').glob('*红色运动鞋*.mp4'))),'-ar','16000','-ac','1','-f','f32le','-']),'<f4')
cfg=dict(name='红色运动鞋',mix='近景推荐',text='',sub=False,studio=True,size=100,height=1920)
out=[]
for gpu,detail in [(False,False),(False,True),(True,True)]:
    mouth=Mouth(pcm,gpu,detail)
    scene=Scene(cfg,load_image(DEMO),10)
    tiles=[]
    for t in [.36,.62,1.14,1.58]:
        im=scene.draw(t,mouth);tiles.append(im[595:795,365:715])
    out.append(np.hstack(tiles))
    a=mouth.net;d=mouth.detail
    inp=np.random.default_rng(1).random((1,6,144,144),dtype='f')
    au=np.zeros((1,40,1024),'f')
    times=[]
    for _ in range(55):
        start=time.perf_counter()
        y=a.run(None,{'input':inp,'audio':au})[0]
        if d:y=d.run(None,{'mouth':y.reshape((1,3,144,144))})[0]
        times.append(1000*(time.perf_counter()-start))
    print(gpu,detail,round(statistics.median(times[5:]),2),flush=True)
cv.imwrite('review02/model_compare.png',np.vstack(out))
