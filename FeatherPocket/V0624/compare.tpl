<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>带货精灵 · 原图抠图对比</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:3vw;max-width:1400px;background:#f3f5f6;font:16px/1.55 system-ui;color:#142533}
small{color:#00756a;letter-spacing:.1em}h1{margin:.15em 0 .5em;font-size:clamp(24px,3vw,38px)}
button,a{font:inherit;border:none;color:inherit;background:white;padding:8px 15px;cursor:pointer;border-radius:24px;text-decoration:none;display:inline-block;margin:3px}
.active{background:#08584e;color:white}section{display:grid;grid-template-columns:.65fr 1fr 1fr;gap:14px}figure{margin:0}
figcaption{padding:10px 0;font-weight:600}span{font-weight:400;font-size:14px;color:#586875}div{height:min(56vh,48vw);overflow:hidden;border-radius:16px;background:#e4e9ee}
img{width:100%;height:100%;object-fit:contain;display:block}figure:not(:first-child) div{background:var(--bg,#202634);cursor:crosshair}
p{color:#4a5964}footer{margin:10px 0;font-size:14px}
@media(max-width:720px){section{grid-template-columns:1fr 1fr;gap:6px}figure:first-child{grid-column:span 2}figure:first-child div{height:24vh}button,a{font-size:14px;padding:6px 10px}span{display:block}}
</style><small>带货精灵 · 离线抠图测试</small><h1>同一张原图，两版自动抠图</h1>
<nav></nav><p id="tip"></p><article></article>
<section><figure><figcaption>原始素材</figcaption><div><img alt="原始素材"></div></figure>
<figure><figcaption>V0.6.23　<span></span></figcaption><div><img alt="旧版抠图"></div></figure>
<figure><figcaption>V0.6.24　<span></span></figcaption><div><img alt="新版抠图"></div></figure></section>
<footer>点击任一抠图同步放大 3 倍，移动指针查看边缘，再次点击复位。尺寸包含透明边距。</footer><aside></aside>
<script>
const rows=ROWS,imgs=[...document.images],caps=document.querySelectorAll('span');
let zoom=false;
function btn(tag,text,fn){const b=document.createElement('button');b.textContent=text;b.onclick=()=>{for(let x of b.parentNode.children)x.classList.toggle('active',x===b);fn()};document.querySelector(tag).append(b)}
function view(x=.5,y=.5){for(let im of imgs.slice(1)){im.style.transformOrigin=x*100+'% '+y*100+'%';im.style.transform=zoom?'scale(3)':'none'}}
for(let im of imgs.slice(1)){let d=im.parentNode;function move(e){const r=d.getBoundingClientRect();view((e.clientX-r.x)/r.width,(e.clientY-r.y)/r.height)}d.onclick=e=>{zoom=!zoom;move(e)};d.onpointermove=e=>{if(zoom)move(e)}}
rows.forEach(([id,name,note,src,o,n])=>btn('nav',name,()=>{
 zoom=false;view();document.querySelector('#tip').textContent=note;
 const links=document.querySelector('aside');links.replaceChildren();
 [src,'results/old/'+id+'.png','results/new/'+id+'.png'].forEach((path,i)=>{imgs[i].src=path;let a=document.createElement('a');a.href=path;a.target='_blank';a.textContent=['打开原图','旧版 PNG','新版 PNG'][i];links.append(a)});
 [o,n].forEach(([w,h],i)=>caps[i].textContent=w+' × '+h)
}));
for(const [label,bg] of [['深色','#202634'],['白色','#fff'],['中灰','#91969a'],['棋盘格','repeating-conic-gradient(#d4d9de 0% 25%,white 0% 50%) 0/24px 24px']])btn('article',label,()=>document.body.style.setProperty('--bg',bg));
document.querySelector('nav button').click();document.querySelector('article button').click()
</script></html>
