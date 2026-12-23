from compose import *
EXAMPLES=[
 ('shoe','红色运动鞋','喜欢亮色穿搭的朋友，看看这双红色运动鞋。红色鞋面搭配白色鞋底，简单的牛仔裤就能搭出层次感。','自然讲解'),
 ('earbuds','蓝牙耳机','通勤想听歌，看看这副白色蓝牙耳机。两只耳机收进一个小盒子，出门随手一拿就能走。','近景推荐'),
 ('chair','折叠椅','周末去露营，别忘了带把折叠椅。看看椅背和交叉支架，选购时记得核对座宽和收纳尺寸。','左右展示'),
 ('solar','太阳能灯','想给院门口添盏灯？看看这款太阳能灯。面板和灯体分开，挑选前记得确认安装位置和线长。','活力开场'),
 ('brush','牙刷','选牙刷，别只看颜色。把刷头放大看一看，再对照自己习惯的刷头大小和刷毛软硬，挑一款适合你的。','卖点拆解')]
def examples():
    folder=ROOT/'examples' if (ROOT/'examples').exists() else DEMO.parent
    return [(str(folder/(code+'.png')),name,text,mix,False) for code,name,text,mix in EXAMPLES]

def batch(cfg,rows,progress,check):
    if len(rows)<2:return run_rows(cfg,rows,progress,check)
    out=Path(cfg['out']).resolve();out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        req=Path(tmp)/'queue.json'
        req.write_text(json.dumps([dict(text=row[2],speed=cfg['speed'],zh=cfg['zh'],en=cfg['en']) for row in rows]),'utf8')
        proc=subprocess.Popen([sys.executable,str(ROOT/'speech.py'),str(req)],creationflags=0x08000000,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:return run_rows(cfg,rows,progress,check,proc,req.parent)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()

def run_rows(cfg,rows,progress,check,proc=None,folder=None):
    report=[];total=len(rows)
    for i,(path,name,text,mix,auto) in enumerate(rows):
        check()
        def step(n,msg,b=None):
            progress(int((100*i+n)/total),f'{i+1}/{total} · {name}   {msg}',b)
        step(0,'读取商品')
        start=time.monotonic()
        current=dict(cfg,name=name,text=text,mix=mix,audio='')
        try:
            im=load_image(path)
            if auto:im=cut(im)
            if proc is not None:
                step(1,'准备批量配音和口型模型')
                source=folder/f'{i}.wav'
                error=source.with_suffix('.err')
                if i==0 and cfg.get('gpu',True):
                    try:networks(True,cfg.get('detail',True))
                    except Exception:pass
                while not source.exists() and not error.exists() and proc.poll() is None:
                    check();time.sleep(.1)
                if error.exists():raise ValueError(error.read_text('utf8'))
                if source.exists():current['audio']=str(source)
            target=export(current,im,step,check)
            record=dict(name=name,video=target.name,backend=current['backend'],seconds=round(time.monotonic()-start,2))
        except InterruptedError:raise
        except Exception as ex:record=dict(name=name,error=str(ex))
        report.append(record)
        step(100,record.get('error','已保存'))
    out=Path(cfg['out']);out.mkdir(exist_ok=True,parents=True)
    (out/('批量记录_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    return report
if __name__=='__main__':
    config=dict(out=str(ROOT.parent/'作品'),gpu=True,height=1920,detail=True,fps=50,zh=17,en=0,tone=1,studio=True,sub=True,size=100,speed=1.2)
    if '--preview' in sys.argv:
        for t in (.7,8.4):
            pics=[]
            for path,name,text,mix,_ in examples():
                scene=Scene(dict(config,name=name,text=text,mix=mix),load_image(path),10)
                pics.append(cv.resize(scene.draw(t),(216,384)))
            cv.imwrite('test'+str(t)+'.jpg',np.hstack(pics))
    elif '--five' in sys.argv:
        print(batch(config,examples(),lambda n,msg,b=None:print(n,msg,flush=True) if b is None or n%5==0 else None,lambda:None))
