from pathlib import Path
import json,re,av
rows=[]
logs=Path('test.log').read_text(encoding='utf-8-sig')
for id,title,desc in [
('shoe','红色帆布鞋','对比鞋子和肩宽的比例，留意鞋底接触阴影和近景切换。'),
('earbuds','蓝牙耳机','同框时缩小充电盒，独立特写推近耳塞。'),
('chair','户外折叠椅','改为全身机位，主播与椅子在木地板上并排展示。'),
('solar','太阳能投光灯','比较太阳能板上沿与主播下巴之间的距离。'),
('brush','薄荷绿牙刷','木桌横放，俯拍时展示手柄纹理与刷头。')]:
 path=Path('results/'+id+'.mp4')
 with av.open(str(path)) as v: dur=v.streams.video[0].frames/50
 line=[l for l in logs.splitlines() if ': '+id+'=' in l][-1]
 a,b=re.search(r'(\d+)=99 .*?(\d+)=6 ',line).groups()
 rows.append([id,title,desc,dur,int(a)/25,int(b)/25])
Path('index.html').write_text(Path('gallery.tpl').read_text(encoding='utf-8-sig').replace('ROWS',json.dumps(rows,ensure_ascii=False)),encoding='utf8')
