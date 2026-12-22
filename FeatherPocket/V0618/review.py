from pathlib import Path
import cv2,numpy as np,subprocess as sp,re,zipfile
ff='../../.offline/bin/ffmpeg.exe'
with zipfile.ZipFile('带货精灵-0.6.18.apk') as apk:
 for i in [*range(6),*range(7,19)]:
  assert apk.getinfo(f'assets/action{i}.bin').file_size>1000000
  if i>=7:assert apk.getinfo(f'assets/rest{i}.bin').file_size>5000
names=['自然讲解','左右展示','近景推荐','卖点拆解','活力开场','下单引导','纯口播 · 自然讲解']
s="""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>小羽动作库 · 带货精灵</title>
<style>body{margin:auto;padding:28px 4%;max-width:1100px;color:#19191d;background:#f2f2f7;font:16px/1.6 system-ui,sans-serif}h1{margin:0}p{color:#595966}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr));gap:20px}article{border-radius:20px;padding:14px;background:white}h2{margin:0 0 8px;font-size:20px}video{width:100%;border-radius:12px}a{color:#0067ce}img{max-width:100%}</style>
<h1>小羽动作库</h1><p>带货精灵 0.6.18　·　同一段红鞋配音，六种镜头组合。下方列出本次实际出镜顺序。更长的配音会增加动作。</p><p><a href="parallel.mp4">六组同屏对比</a>（上排自然、左右、近景，下排卖点、活力、下单）　 <a href="带货精灵-0.6.18.apk">下载安装包</a></p><main>"""
log=Path('mixes.log').read_text(encoding='utf8')
rows=[];cmd=[ff,'-v','error','-y']
for i,name in enumerate(names):
 f=f'results/mix{i}.mp4'
 sp.run([ff,'-v','error','-xerror','-i',f,'-map','0:a','-map','0:v','-f','null','-'],check=True)
 cap=cv2.VideoCapture(f);n=int(cap.get(7));assert cap.get(5)==25 and cap.get(3)==720 and cap.get(4)==1280
 data=re.findall(r'(\d+)=(\S+)',re.search('mix%d=(.*)'%i,log)[1])
 print(name,n,data)
 row=[]
 for j,(k,a) in enumerate(data):
  stop=int(data[j+1][0]) if j+1<len(data) else n
  cap.set(1,(int(k)+stop)//2);row.append(cv2.resize(cap.read()[1],(153,272)))
 cap.release()
 cv2.imwrite(f'results/poster{i}.jpg',row[0])
 if i<6:rows.append(np.hstack(row));cmd.extend(['-i',f])
 s+=f'<article><h2>{name}</h2><video poster="results/poster{i}.jpg" controls playsinline preload="none" src="{f}"></video><p>'+ ' → '.join(a for k,a in data)+'</p></article>'
cv2.imwrite('summary.jpg',np.vstack(rows))
Path('index.html').write_text(s+'</main><h2>如何选择</h2><p>首页点击「主播动作」，选择组合或滑到下方点选单个动作。添加商品后沿用已选动作。</p><img src="home.png" width="320"> <img src="menu.png" width="320"> <img src="poses.png" width="320">',encoding='utf8')
filters=';'.join(f'[{i}:v]scale=360:640[v{i}]' for i in range(6))+';'+''.join(f'[v{i}]' for i in range(6))+'xstack=inputs=6:layout=0_0|360_0|720_0|0_640|360_640|720_640[out]'
sp.run(cmd+['-filter_complex',filters,'-map','[out]','-map','0:a','-c:v','libx264','-crf','18','-preset','veryfast','-c:a','copy','-movflags','+faststart','parallel.mp4'],check=True)

