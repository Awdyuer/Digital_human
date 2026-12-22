from pathlib import Path
import av,re
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>带货精灵 · 商品展示样片</title>
<style>body{margin:auto;max-width:1060px;padding:4vw;background:#f3f5f2;color:#113932;font:16px/1.65 system-ui}header{font-weight:650;color:#337263;letter-spacing:2px}h1{font-size:clamp(24px,4vw,38px);margin:.3em 0}main{display:grid;grid-template-columns:minmax(285px,40%) 1fr;gap:4%;margin-top:1em}video{max-height:80vh;width:100%;border-radius:20px;background:#14211c}article{align-self:center}button,a{background:white;border-radius:16px;color:inherit;padding:10px 15px;margin:0 5px 8px 0;border:1px solid #d0ded8;cursor:pointer;text-decoration:none;font:inherit;display:inline-block}button.selected{background:#105442;color:white}img{max-width:100%;border-radius:13px}p{color:#48635c}h2{margin:.3em 0}#grid{padding:0;border:0}@media(max-width:720px){main{display:block}video{max-height:55vh}body{padding:12px}button,a{font-size:14px;padding:6px 9px}}</style>
<header>带货精灵　/　V0.6.21</header><h1>五件商品，五段讲解</h1><p>720 × 1280　·　50 帧 / 秒　·　安卓本机离线合成</p><nav></nav>
<main><video playsinline preload="metadata" controls></video><article><h2></h2><p id="info"></p><div id="jump"></div><a id="grid" target="_blank"><img></a><br><a id="full">打开原视频</a><a href="../V0620/results/shoe50.mp4">对照上一版红鞋</a></article></main>
<script>const data=DATA;
const $=s=>document.querySelector(s),v=$('video');
function button(sel,text,fn){const b=document.createElement('button');b.textContent=text;b.onclick=fn;$(sel).append(b)}
function show(i){const [id,title,desc,dur,cut,macro]=data[i];v.src='results/'+id+'.mp4';$('#full').href=v.src;$('h2').textContent=title+' · '+dur+' 秒';$('#info').textContent=desc;
$('img').src=$('#grid').href='results/'+id+'.jpg';$('#jump').replaceChildren();
for(const [label,t] of [['主播开场',0],['商品全景',cut],['细节放大',macro],['收尾',dur-2.5]])button('#jump',label,()=>{v.currentTime=t;v.play()});
document.querySelectorAll('nav button').forEach((b,j)=>b.classList.toggle('selected',i===j))}
data.forEach((x,i)=>button('nav',x[1],()=>show(i)));show(0)</script></html>"""
import json
rows=[]
logs=Path('test.log').read_text(encoding='utf-8-sig')+'\n'+Path('retest.log').read_text(encoding='utf-8-sig')
for id,title,desc in [('shoe','红色帆布鞋','沿用上一版的配音。观察鞋底和台面的接触，再看鞋带与鞋面特写。'),('earbuds','蓝牙耳机','保留左右耳机和充电盒，放大耳塞。'),('chair','户外折叠椅','落地展示，聚焦交叉支架和椅脚。'),('solar','太阳能投光灯','先看灯体和太阳能板，再推近灯面。'),('brush','薄荷绿牙刷','台面横放、俯拍全景与刷头特写。')]:
 path=Path('results/'+id+'.mp4')
 with av.open(str(path)) as v: dur=v.streams.video[0].frames/50
 line=[l for l in logs.splitlines() if ': '+id+'=' in l][-1]
 a,b=re.search(r'(\d+)=99 .*?(\d+)=6 ',line).groups()
 rows.append([id,title,desc,dur,int(a)/25,int(b)/25])
Path('index.html').write_text(html.replace('DATA',json.dumps(rows,ensure_ascii=False)),encoding='utf8')
