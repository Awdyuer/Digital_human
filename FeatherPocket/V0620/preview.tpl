<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>带货精灵 · 红鞋帧率对比</title>
<style>
*{box-sizing:border-box}body{background:#f4f6f5;color:#123732;font:16px/1.65 system-ui;margin:0}main{display:grid;grid-template-columns:minmax(270px,43%) 1fr;max-width:1040px;gap:4%;padding:4vh 4vw;margin:auto}video{width:100%;max-height:90vh;border-radius:18px;background:#13221e}section{align-self:center}h1{font-size:30px;margin:4px 0 12px}small{letter-spacing:.08em;color:#487065}nav{display:flex;gap:6px;flex-wrap:wrap;margin:14px 0}button,a{color:#065e50;cursor:pointer;background:white;border:1px solid #dfe6e4;border-radius:12px;font:inherit;padding:8px 13px}button.active{background:#086457;color:white}p{color:#435c55}a{display:inline-block;text-decoration:none}h3{margin:18px 0 4px}#stat{font-weight:bold}@media(max-width:700px){main{display:block}video{max-height:53vh}h1{font-size:23px}section{padding:12px 0}button{padding:6px 10px}}
</style>
<main><video controls playsinline preload="auto" src="results/shoe30.mp4"></video><section>
<small>带货精灵　/　V0.6.20　·　720 × 1280</small>
<h1>红色帆布鞋 · 帧率对比</h1>
<p>同一段配音和六个动作。切换帧率时保留播放位置。用正常速度观察流畅度，用慢放检查手指和唇边。</p>
<nav id="rates"><button>25 帧</button><button class="active">30 帧</button><button>50 帧</button></nav>
<div id="stat"></div>
<h3>跳到关键动作</h3><nav id="cuts"><button>开场挥手</button><button>递掌说话</button><button>鞋面放大</button><button>托掌展示</button><button>低头抬头</button></nav>
<nav id="speed"><button class="active">正常速度</button><button>半速</button><button>四分之一速</button></nav>
<a href="comparison.jpg">查看口型对比图</a>
<p>对比图从上到下每两行一组，依次为 25、30、50 帧。导出时间来自安卓模拟器。</p></section></main>
<script>
const v=document.querySelector('video'), stat=document.querySelector('#stat')
function bind(id,fn){const bs=document.querySelectorAll('#'+id+' button');bs.forEach((b,i)=>b.onclick=()=>{bs.forEach(x=>x.classList.toggle('active',x===b));fn(i)})}
const stats=['37.6 秒 · 17.0 MB','43.3 秒 · 19.3 MB','TIME50 秒 · SIZE50 MB']
function show(i){stat.textContent='导出用时 '+stats[i]}show(1)
let speed=1
bind('rates',i=>{let pos=v.currentTime,playing=!v.paused;show(i);v.onloadedmetadata=()=>{v.currentTime=pos;v.playbackRate=speed;if(playing)v.play()};v.src='results/shoe'+[25,30,50][i]+'.mp4'})
bind('cuts',i=>{v.currentTime=[.2,3.48,10.16,11.92,15.64][i];v.play()})
bind('speed',i=>v.playbackRate=speed=[1,.5,.25][i])
</script></html>
