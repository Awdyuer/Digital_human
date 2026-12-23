from pathlib import Path
import json,shutil
folder=Path('WindowsV031')
meta=[]
for name in ('红色运动鞋','蓝牙耳机','折叠椅','太阳能灯','牙刷'):
    p=Path('review031')/(name+'.json')
    if not p.exists():continue
    meta.append(json.loads(p.read_text('utf8')))
    dst=folder/'预览';dst.mkdir(exist_ok=True)
    shutil.copyfile(p.with_suffix('.jpg'),dst/(name+'.jpg'))
    shutil.copyfile(p.parent/(Path(meta[-1]['file']).stem+'.jpg'),dst/(name+'封面.jpg'))
html="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name="viewport" content="width=device-width, initial-scale=1">
<title>带货精灵 · Windows V0.3 样片</title>
<style>
*{box-sizing:border-box}body{background:#edf3f3;color:#173638;margin:0;font:15px/1.6 "Microsoft YaHei",sans-serif}
main{max-width:1100px;margin:auto;padding:26px}header,.actions{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}h1,h2{margin:0}h1{font-size:25px}small{color:#00745e;font-weight:700;letter-spacing:.15em}section{display:grid;grid-template-columns:minmax(265px,390px) 1fr;gap:26px;margin-top:20px}
article{border-radius:20px;background:white;padding:20px}video{width:100%;border-radius:20px;max-height:77vh;background:#172e33;aspect-ratio:9/16}
button,a{cursor:pointer;border:none;padding:9px 14px;font:inherit;color:#145244;background:#e9f4f1;border-radius:11px;text-decoration:none}
button:hover,a:hover{background:#d3e8df}button.on,a{color:white;background:#006b58}
#list{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:20px 0}#list button{padding:5px;font-size:13px}img{display:block;width:100%;border-radius:8px}#list img{margin-bottom:6px}p{color:#546b72}
#strip{cursor:pointer;margin:10px 0}#clock{font-variant-numeric:tabular-nums}
@media(max-width:780px){section{grid-template-columns:1fr}main,article{padding:12px}video{max-height:57vh}#list{gap:4px}#list button{font-size:11px}}
</style><main><header><div><small>带货精灵　 /　 WINDOWS V0.3</small><h1>小羽 · 五款商品生成效果预览</h1></div><b>1080 × 1920　/　50 fps</b></header>
<section><video controls playsinline id="video" preload="metadata"></video><article><div class="actions"><h2 id="name"></h2><span id="time"></span></div><div id="list"></div><div class="actions"><b>分镜抽帧</b><span id="clock"></span></div><img id="strip" alt="六帧画面，点击跳转"><p>点击抽帧跳到对应镜头。按左右键逐帧查看口型。</p><div class="actions"><button id="prev">上一帧</button><button id="next">下一帧</button><button id="slow">慢放 0.5×</button><a download id="save">保存视频</a></div><p>使用原商品抠图和小羽动作底片，在电脑上离线合成。主播底片为 720 × 1260，口型经过二倍细节增强，商品和字幕按导出尺寸绘制。</p></article></section></main>
<script>
const items=DATA,q=id=>document.getElementById(id),v=q("video");
function choose(i){
 v.pause();let a=items[i];v.src="作品/"+a.file;q("save").href=v.src;
 q("name").textContent=a.name;q("strip").src="预览/"+a.name+".jpg";q("time").textContent=a.seconds.toFixed(2)+" 秒 · "+a.frames+" 帧";
 q("strip").onclick=e=>{v.pause();v.currentTime=Math.floor(a.frames*[.06,.27,.45,.61,.69,.91][Math.min(5,Math.floor(e.offsetX/e.target.clientWidth*6))])/50};
 Array.from(q("list").children).forEach((el,j)=>el.classList.toggle("on",i===j));
}
items.forEach((a,i)=>{let b=document.createElement("button"),img=new Image();img.src="预览/"+a.name+"封面.jpg";b.append(img,a.name);b.onclick=()=>choose(i);q("list").append(b)});
function move(d){v.pause();v.currentTime=Math.min(v.duration-.02,Math.max(0,(Math.round(v.currentTime*50)+d)/50))}
q("prev").onclick=()=>move(-1);q("next").onclick=()=>move(1);q("slow").onclick=()=>{let slow=v.playbackRate==1;v.defaultPlaybackRate=v.playbackRate=slow?0.5:1;q("slow").classList.toggle("on",slow)};
v.ontimeupdate=()=>q("clock").textContent=v.currentTime.toFixed(2)+" 秒";document.onkeydown=e=>{if(e.key=="ArrowRight"||e.key=="ArrowLeft"){e.preventDefault();move(e.key=="ArrowLeft"?-1:1)}};choose(0)
</script></html>"""
(folder/'样片预览.html').write_text(html.replace('DATA',json.dumps(meta,ensure_ascii=False)).replace('生成效果','合成效果'),encoding='utf8')
