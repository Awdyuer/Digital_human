"""Run with WindowsV031/runtime/python.exe from DesktopStudio."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'WindowsV031/app'))
from batch import *

def verify():
    folder=Path('review031').resolve()
    folder.mkdir(exist_ok=True)
    cfg=dict(out=str(folder),gpu=False,height=1920,detail=True,fps=50,zh=17,en=0,tone=1,studio=False,sub=True,size=100,speed=1.2,name='蓝牙耳机',text='出门带上蓝牙耳机',mix='左托展示')
    item=load_image(examples()[1][0])
    assert plan('双掌托底',4.44,True)==[(0,4.44,3)]
    assert Take(1,False,1).start>1.3
    for mix in list(MIX)+list(SINGLE):
        for studio in (True,False):
            scene=Scene(dict(cfg,studio=studio,mix=mix),item,10)
            assert scene.draw(.17).shape==(1920,1080,3)
    print('50 preview paths OK',flush=True)
    if projector():
        scene=Scene(dict(cfg,studio=True,mix='自然讲解'),item,10)
        cpu=scene.draw(.73)
        scene.gpu=projector()
        gpu=scene.draw(.73)
        error=np.mean(cv.absdiff(cpu,gpu))
        print('GPU/CPU mean difference',error,flush=True)
        assert error<3
    cfg['audio']=str(folder/'cpu03.wav')
    subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','sine=frequency=340:duration=1.5',cfg['audio']],check=True)
    movie=export(cfg,item,lambda *x:None,lambda:None)
    cap=cv.VideoCapture(str(movie))
    assert [cap.get(i) for i in (3,4,5,7)]==[1080,1920,50,75]
    assert cfg['backend']=='CPU / x264'
    print(movie,cfg['backend'],cap.get(7))
if __name__=='__main__':verify()

