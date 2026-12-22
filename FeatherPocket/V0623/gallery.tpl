<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>带货精灵 · 暖木直播间</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f9f6f0;color:#332c26;font:16px/1.6 system-ui}
main{max-width:1080px;margin:auto;padding:3.5vh 4vw}h1{margin:0 0 16px;font-size:clamp(23px,3vw,36px);font-weight:650}
header{color:#775b3e;font-size:14px;letter-spacing:.12em}nav{display:flex;flex-wrap:wrap;gap:8px}
button,a{font:inherit;display:inline-block;background:#fffdf9;color:#593b24;padding:8px 16px;text-decoration:none;cursor:pointer;border-radius:30px;border:1px solid #e1d7c8}button.active{color:#fff;background:#285049;border-color:#285049}
section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr)) minmax(185px,.75fr);gap:18px;margin-top:20px}video{width:100%;background:#2b2824;border-radius:16px;max-height:70vh}figure{margin:0;min-width:0}figcaption{padding:6px 0;font-weight:600}
aside{align-self:center}p{color:#715e52}aside button,aside a{margin:3px 3px 3px 0;font-size:14px}#compare,#still{display:block;max-width:100%;border-radius:14px}h2{margin:22px 0 8px;font-size:19px}
@media(max-width:800px){section{grid-template-columns:1fr 1fr;gap:8px}aside{grid-column:1/-1}button,a{font-size:14px;padding:6px 10px}p{margin:.4em 0}main{padding:3vw}figcaption{font-size:14px}}
</style>
<main><header>带货精灵 / V0.6.23</header><h1>空间光影 · 50 帧对比</h1><nav></nav><section>
<figure><figcaption>新版 · 空间光影</figcaption><video id="now" playsinline controls preload="metadata"></video></figure>
<figure><figcaption>上一版 · 暖木直播间</figcaption><video id="old" muted playsinline preload="metadata"></video></figure>
<aside><b id="name"></b><p id="copy"></p><div id="jump"></div><div id="speed"></div><p>左侧控制两版播放，右侧静音。暂停后可用左右键逐帧查看。</p>
<a id="open">单独播放新版</a><a href="带货精灵-0.6.23.apk">安卓安装包</a></aside></section>
<h2>接触区域 · 上为旧版，下为新版</h2><img id="compare" alt="两版同一时刻的商品局部画面"><h2>新版分镜</h2><img id="still" alt="按时间排列的十二张分镜">
</main><script>
const data=ROWS;
const $=s=>document.querySelector(s), a=$('#now'),b=$('#old');
function sync(){if(b.readyState&&Math.abs(b.currentTime-a.currentTime)>.07)b.currentTime=a.currentTime}
a.onplay=()=>{sync();b.play().catch(()=>{})};a.onpause=()=>b.pause();a.onseeking=sync;a.ontimeupdate=sync;a.onratechange=()=>b.playbackRate=a.playbackRate;
function button(parent,text,fn){let el=document.createElement('button');el.textContent=text;el.onclick=fn;$(parent).append(el)}
function show(k){
 const [id,title,copy,dur,h,m]=data[k];a.pause();b.pause();a.src=$('#open').href='results/'+id+'.mp4';b.src='../V0622/results/'+id+'.mp4';
 $('#compare').src='results/'+id+'-compare.jpg';
 $('#still').src='results/'+id+'.jpg';$('#name').textContent=title+' · '+dur+' 秒';$('#copy').textContent=copy;
 $('#jump').replaceChildren();for(const [text,t] of [['主播同框',0],['全景',h],['特写',m],['收尾',dur-2]])button('#jump',text,()=>{a.currentTime=t;sync();a.play()});
 const cue={solar:['看手掌遮挡',2],brush:['看手影',2],chair:['看椅脚',4.5],shoe:['看鞋跟',5],earbuds:['看盒底',5]}[id];
 button('#jump',cue[0],()=>{a.pause();b.pause();a.currentTime=b.currentTime=cue[1]});
 document.querySelectorAll('nav button').forEach((el,i)=>el.classList.toggle('active',k===i))
}
for(const speed of [.25,.5,1])button('#speed',speed+'×',()=>{a.playbackRate=b.playbackRate=speed});
document.addEventListener('keydown',e=>{
 if(!['ArrowLeft','ArrowRight'].includes(e.key)||!a.duration)return;
 e.preventDefault();a.pause();b.pause();
 const t=Math.max(0,Math.min(a.duration-.02,(Math.round(a.currentTime*50)+(e.key==='ArrowLeft'?-1:1))/50));
 a.currentTime=b.currentTime=t
});
data.forEach((row,i)=>button('nav',row[1],()=>show(i)));show(0)
</script></html>
