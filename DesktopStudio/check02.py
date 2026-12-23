import sys,json,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'WindowsV031/app'))
from batch import *
from collections import Counter
def providers():
    for name in ('feathertalk_144','lip_detail'):
        options=ort.SessionOptions(); options.enable_mem_pattern=False;options.enable_profiling=True
        options.profile_file_prefix='review031/'+name
        options.log_severity_level=3
        model=ort.InferenceSession(str(A/(name+'.onnx')),options,providers=['DmlExecutionProvider','CPUExecutionProvider'])
        data={'mouth':np.zeros((1,3,144,144),'f')} if name=='lip_detail' else {'input':np.zeros((1,6,144,144),'f'),'audio':np.zeros((1,40,1024),'f')}
        model.run(None,data)
        profile=json.loads(Path(model.end_profiling()).read_text('utf8'))
        print(name,Counter(x['args']['provider'] for x in profile if x.get('args',{}).get('provider')),flush=True)
if __name__=='__main__':
    Path('review031').mkdir(exist_ok=True)
    providers()
    config=dict(out='review031',gpu=False,height=1280,detail=False,fps=50,zh=11,en=1,tone=0,studio=False,sub=True,size=100,speed=1.2,name='运动鞋',text='离线导出',mix='经典棚拍')
    demo=next((ROOT.parent/'作品').glob('*红色运动鞋*.mp4'),None)
    if demo:config['audio']=str(demo)
    res=export(config,load_image(DEMO),lambda *a:None,lambda:None)
    c=cv.VideoCapture(str(res));print(config['backend'],c.get(3),c.get(4),c.get(5),c.get(7),flush=True)
    assert c.get(3)==720 and c.get(4)==1280 and c.get(5)==50
    for mix in list(MIX)+list(SINGLE):
        for studio in (True,False):
            assert Scene(dict(config,studio=studio,mix=mix,height=1920),load_image(DEMO),10).draw(.17).shape==(1920,1080,3)
    print('50 preview paths OK')
