from pathlib import Path
import json,re,av
rows=[]
logs=Path('test.log').read_text(encoding='utf-8-sig')
for id,title,desc in [
('shoe','红色帆布鞋','看鞋跟下的投影是否与鞋底相连，再看鞋面的侧光。'),
('earbuds','蓝牙耳机','观察白色充电盒底部的暖色反光和桌面接触线。'),
('chair','户外折叠椅','看前后椅脚的分散支点，以及支架在地板上的投影。'),
('solar','太阳能投光灯','新版开场改为向前递掌，观察第 2 秒手掌与灯面的遮挡顺序。'),
('brush','薄荷绿牙刷','看开场右侧手掌前伸时，刷头附近的手影与桌面接触。')]:
 path=Path('results/'+id+'.mp4')
 with av.open(str(path)) as v: dur=v.streams.video[0].frames/50
 line=[l for l in logs.splitlines() if ': '+id+'=' in l][-1]
 a,b=re.search(r'(\d+)=99 .*?(\d+)=6 ',line).groups()
 rows.append([id,title,desc,dur,int(a)/25,int(b)/25])
Path('index.html').write_text(Path('gallery.tpl').read_text(encoding='utf-8-sig').replace('ROWS',json.dumps(rows,ensure_ascii=False)),encoding='utf8')
