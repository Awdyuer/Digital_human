'use strict';
const el=id=>document.getElementById(id)
const paths={
  film:'M3 5h18v14H3z M7 5v14 M17 5v14 M3 10h4 M17 10h4 M3 15h4 M17 15h4',
  layers:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5M2 16l10 5 10-5',
  upload:'M12 16V3 M7 8l5-5 5 5M4 14v4a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-4',
  crop:'M6 2v16h16M2 6h16v16',
  mask:'M3 8V5q0-2 2-2h3m8 0h3q2 0 2 2v3M3 16v3q0 2 2 2h3m8 0h3q2 0 2-2v-3M9 8l7-1 1 7-5 3-5-3z',
  right:'m9 5 7 7-7 7',refresh:'M20 5v5h-5M4 19v-5h5M20 10a8 8 0 0 0-15-2M4 14a8 8 0 0 0 15 2',
  image:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2z M3 17l5-5 4 3 4-5 5 5M10 8a1 1 1 1 1-2 0 1 1 1 1 1 2 0',
  download:'M12 3v13m-5-5 5 5 5-5M4 16v4h16v-4',
  bookmark:'M6 21V5q0-2 2-2h8q2 0 2 2v16l-6-4z',
  listen:'M3 10v4m4-8v12m5-15v18m5-15v12m4-8v4',
  spark:'M10 4c1.2 6 2.5 7 8 8-5.5.9-6.8 2-8 8-1-6-2.6-7-8-8 5.4-1 7-2 8-8zM19 2v6m-3-3h6m-3 12v4m-2-2h4',
  close:'m6 6 12 12 M18 6 6 18',play:'M6 4l14 8-14 8z',
  trash:'M3 6h18M9 3h6M6 6l1 15h10l1-15M10 10v7m4-7v7',check:'M4 12l5 5L20 6'
}
function icon(k){
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path')
 for(const [k,v] of Object.entries({viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-linecap':'round','stroke-linejoin':'round','stroke-width':'1.8','aria-hidden':'true'}))svg.setAttribute(k,v)
 path.setAttribute('d',paths[k]);svg.append(path);return svg
}
document.querySelectorAll('[data-icon]').forEach(n=>n.append(icon(n.dataset.icon)))
function node(tag,label,cls=''){
 const e=document.createElement(tag);e.className=cls
 if(label!=null)e.textContent=label
 return e
}
const button=(t,fn,cls='quiet')=>{const b=node('button',t,cls);b.onclick=()=>safe(fn);return b}
function listen(id,fn){el(id).onclick=()=>safe(fn)}
let toastTimer
function notify(t){
 const msg=el('notice')
 clearTimeout(toastTimer)
 if(!t){msg.hidden=true;return}
 const parent=Array.from(document.querySelectorAll('dialog[open]')).at(-1)||document.body
 parent.append(msg);msg.hidden=false;msg.textContent=t
 toastTimer=setTimeout(()=>msg.hidden=true,5200)
}
async function safe(fn){
 try{return await fn()}catch(e){notify(e.message||'操作失败，请稍后再试')}
}
async function request(url,opt){
 const r=await fetch('/api/'+url,opt)
 if(!r.ok){
  const error=(await r.json().catch(()=>({}))).detail
  throw Error(typeof error==='string'?error:'请检查设置和文件后重试')
 }
 return r
}
async function api(url,body){
 const opt=body===undefined?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}
 return (await request(url,opt)).json()
}
async function ask(title,note,ok='确认'){
 el('questionText').textContent=title;el('questionNote').textContent=note
 const dialog=el('question')
 el('ok').textContent=ok;el('ok').onclick=()=>dialog.close('ok')
 dialog.returnValue='';dialog.showModal()
 return new Promise(resolve=>dialog.addEventListener('close',()=>resolve(dialog.returnValue==='ok'),{once:true}))
}
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close(''))
const items=[],own=['name','points','group','text','category','size','emphasis']
const flags=['blink','expression','gaze','sub','follow','adaptive']
const controls=['preset','lip_quality','mix','studio','speed','zh','en','tone','motion','delivery','target_seconds',...flags]
let options,active,initialDemo,view='original',mediaUrl,seq=0,voiceSeq=0,playUrl,lock=false,selection
function tab(key){
 for(const b of el('tabs').children){
    b.classList.toggle('selected',b.dataset.tab===key)
    b.setAttribute('aria-pressed',b.dataset.tab===key)
    el(b.dataset.tab).hidden=b.dataset.tab!==key
 }
 el('fields').scrollTop=0
}
for(const b of el('tabs').children)b.onclick=()=>tab(b.dataset.tab)
function config(p){
 const c={name:p.name.trim(),text:p.text.trim(),size:+p.size,category:p.category,emphasis:p.emphasis||'',auto:p.auto,subject:p.subject,crop:p.crop||null}
 for(const f of controls)c[f]=flags.includes(f)?el(f).checked:el(f).value
 c.background=c.studio==='source'?'studio':c.studio
 c.studio=c.studio!=='source'
 c.draft_style=Math.max(0,el('style').selectedIndex)
 for(const f of ['speed','zh','en','tone','target_seconds'])c[f]=+c[f]
 return c
}
function product(){
 if(!active)throw Error('请先导入一件商品')
 return active
}
function validate(c){
 if(!c.name||c.name.length>60)throw Error('请填写 60 字以内的商品名')
 if(!c.text)throw Error('请先为「'+c.name+'」填写口播稿')
 if(c.text.length>600)throw Error('「'+c.name+'」的稿件超过 600 字')
 return c
}
function summaries(){
 el('words').textContent=el('text').value.length+' / 600'
 el('sizeOut').textContent=el('size').value+'%'
 el('speedOut').textContent=el('speed').value+'×'
 el('spec').textContent=el('preset').selectedOptions[0].text
 el('go').querySelector('span').textContent=items.length>1?'批量生成 '+items.length+' 条':'生成视频'
 el('go').disabled=!items.length||lock
 el('number').textContent=items.length+' 件'
 const orig=el('delivery').value==='original'
 el('emphasis').disabled=orig
 el('voiceTip').textContent=orig?'保留原声节奏，重读词暂不生效。':(el('target_seconds').value==='18'&&el('text').value.trim().length<90?'18秒建议填写约90–130个中文字符，当前会保持自然语速并可能短于18秒。':'默认强调商品名。中英文分行后会分别使用对应声音。')
 el('gaze').disabled=!el('expression').checked
 el('adaptive').disabled=el('preset').value!=='high'
 const fast=el('preset').value==='fast'
 el('lipControls').hidden=fast
 const lip=fast?'720p 使用 144 快速口型。':{
   auto:'远景和大幅侧转用 192，其他近景用 256。每段镜头锁定一个模型。',
   natural:'人物镜头固定使用 256，增强口腔细节。',
   light:'人物镜头固定使用 192，适合批量生成。'
 }[el('lip_quality').value]
 const mode=el('preset').value==='high'&&el('adaptive').checked?
   '快速开合逐帧计算，平稳段允许补间。':'发声时逐帧计算口型。'
 el('lipHint').textContent=lip+'发声时自动校正唇峰和左右嘴角。商品特写暂停口型计算。'+mode
 const mix=el('mix').value,hint=options?.mix_hints?.[mix]
 const single=options?.mix_groups?.['单个动作']?.includes(mix)
 el('motionHint').textContent=hint?hint+' 短于 6.6 秒只用一个动作。':
   single?'保持当前动作，约 9.8 秒以上穿插商品特写。':
   options?.mix_groups?.['自动组合']?.includes(mix)&&el('follow').checked?
   '按文案和停顿安排动作。约 6.6 秒起穿插商品特写。':'按组合顺序展示。约 6.6 秒起穿插商品特写。'
}
function showList(){
 el('list').replaceChildren()
 for(const p of items){
   const b=button('',()=>select(p),p===active?'active':'')
   const img=new Image();img.src=p.url;img.alt=''
   const desc=node('span',p.name||'未命名商品')
   desc.append(node('small',p.text.trim()?p.text.length+' 字 · '+p.size+'%':'待填写口播稿'))
   b.append(img,desc);if(p===active){const tick=node('i');tick.append(icon('check'));b.append(tick)}
   el('list').append(b)
 }
 summaries()
}
function stopAudio(){
 voiceSeq++
 const player=el('player')
 player.pause();player.removeAttribute('src');player.load()
 if(playUrl)URL.revokeObjectURL(playUrl)
 playUrl=null;el('audioWrap').hidden=true
 el('duration').textContent='1 – 30 秒'
}
function stage(mode,caption){
 view=mode
 for(const b of el('views').children){
   b.classList.toggle('selected',b.dataset.view===mode)
   b.setAttribute('aria-pressed',b.dataset.view===mode)
 }
 el('portrait').classList.toggle('isolate',mode==='isolate')
 el('pic').hidden=mode==='movie'||!active
 el('empty').hidden=!!active||mode==='movie'
 el('video').hidden=mode!=='movie'
 if(mode!=='movie'){el('video').pause();el('video').removeAttribute('src')}
 el('caption').textContent=caption
 el('story').hidden=true;el('saveCut').hidden=mode!=='isolate'
 el('loading').hidden=true
 if(mediaUrl){URL.revokeObjectURL(mediaUrl);mediaUrl=null}
}
function original(){
 seq++
 stage('original',active?'商品原图':'未选择商品')
 if(active)el('pic').src=active.url
 else el('pic').removeAttribute('src')
}
function clearAnalysis(){
 el('selectionTools').hidden=true;el('analysis').className=''
 el('analysis').textContent=active?.auto?'切换到抠图，查看主体和遮挡修复结果。':'保留原图或手动框选的矩形区域。'
 el('matched').textContent='每件商品可单独调整尺寸'
 el('undoCrop').hidden=!active?.crop
}
function select(p){
 stopAudio();active=p
 el('fields').scrollTop=0;el('text').scrollTop=0
 for(const f of own)el(f).value=p?.[f]??(f==='size'?100:f==='category'?'auto':'')
 el('auto').checked=p?.auto??true
 clearAnalysis();original();showList();draftHint()
 if(p?.info)showInfo(p.info)
}
function add(file,name,text=''){
 if(initialDemo&&items.length===1&&active===initialDemo){
   URL.revokeObjectURL(initialDemo.url);items.pop()
 }
 initialDemo=null
 const p={file,url:URL.createObjectURL(file),name:name.slice(0,60),text,group:'',points:'',emphasis:'',category:'auto',size:100,auto:true,subject:0}
 items.push(p);select(p);return p
}
function load(files){
 const bad=[]
 for(const f of files){
   if(f.size>12*1024*1024||!['image/png','image/jpeg','image/webp'].includes(f.type)){bad.push(f.name);continue}
   scheduleDraft(add(f,f.name.replace(/\.[^.]+$/,'')))
 }
 if(bad.length)notify('已跳过 '+bad.length+' 项。请用 12 MB 以内的 PNG、JPEG 或 WebP。')
}
async function example(k){
 const r=await fetch('/examples/'+k)
 if(!r.ok)throw Error('示例读取失败')
 const examples={shoe:'白衬衫配牛仔裤，先看看这双红鞋的整体鞋型。鞋带和鞋面采用同色设计，视觉上更完整，日常搭配也比较容易。再留意鞋头、鞋跟和鞋底的比例，按自己的脚型和穿着习惯慢慢比较。',chair:'周末去公园，带把折叠椅会更方便。先看这把椅子的整体结构，再留意底部的交叉支架和座面高度。展开时需要保持稳定，收起后也要考虑放进车里或家中哪个位置。',brush:'早上好，来看看这支牙刷。刷毛是薄荷绿和白色相间的，整体看起来清爽。再观察刷头大小、刷毛排列和手柄粗细，按照自己的握持习惯和口腔清洁需求选择合适的设计。',earbuds:'出门听歌，看看这副白色蓝牙耳机。两只耳机可以收进同一个小盒子，放进包里更容易整理。除了外观，也要留意佩戴方式、收纳大小和日常连接设备的习惯，这样比较会更全面。',solar:'院子里想添一盏灯，可以先看看这款太阳能灯。上面是太阳能板，下面是灯体，结构比较直观。安装前要确认每天能晒到阳光的位置，再根据照明范围、安装高度和摆放方式判断是否适合。'}
 const demo=add(await r.blob(),options.examples[k],examples[k])
 await display('preview')
 return demo
}
listen('drop',()=>el('files').click())
el('files').onchange=e=>{load(e.target.files);e.target.value=''}
el('drop').ondragover=e=>{e.preventDefault();el('drop').classList.add('drag')}
el('drop').ondragleave=()=>el('drop').classList.remove('drag')
el('drop').ondrop=e=>{e.preventDefault();el('drop').classList.remove('drag');load(e.dataTransfer.files)}
document.addEventListener('paste',e=>{
 if(e.clipboardData?.files.length&&!document.querySelector('dialog[open]')){e.preventDefault();load(e.clipboardData.files)}
})
listen('remove',async()=>{
 const p=product()
 if(p.text&&!initialDemo&&!await ask('移除「'+p.name+'」？','当前未保存的口播稿也会移除。已生成的任务仍会保留。','移除'))return
 URL.revokeObjectURL(p.url);items.splice(items.indexOf(p),1);select(items[0])
})

function showInfo(info){
 const p=active
 p.info=info
 const labels={play:'播放键',toolbar:'工具栏',live:'直播浮窗',ribbon:'促销条'}
 const changes=info.repairs.map(k=>labels[k]).join('、')
 let desc=info.source==='alpha'?'已保留透明通道。':info.source==='original'?'保留原图。':
          (info.hero?'已定位商品主图。':'已分离主体。')+(changes?'修复区域含'+changes+'。':'')
 if(info.review)desc+=changes?'遮挡处为推测补全，请核对。':info.options>1?'有相近候选，请核对主体。':'请核对轮廓，必要时手动框选。'
 el('analysis').className=info.review?'warn':''
 el('analysis').textContent=desc
 el('subject').replaceChildren()
 for(let i=0;i<info.options;i++)el('subject').add(new Option(i?'候选主体 '+(i+1):'自动推荐',i))
 el('subject').value=info.selection
 el('selectionTools').hidden=info.options<2
}
function shots(rows,idx,play=false){
 el('timeline').replaceChildren();el('story').hidden=!rows.length
 if(!rows.length)return
 rows.forEach((s,i)=>{
   const b=button(s.label,()=>{
     if(play){el('video').currentTime=s.start;shots(rows,i,true)}
     else return display('preview',i)
   },idx===i?'selected':'')
   b.title=s.phrase
   el('timeline').append(b)
 })
 const s=rows[idx]
 el('shotHint').textContent=(play?'':'预计 ')+s.start.toFixed(1)+' – '+s.end.toFixed(1)+' 秒 · '+s.phrase
}
let pendingPreview=Promise.resolve()
function display(mode,which=0){
 const token=++seq
 // At most one image request from this tab. Skip superseded selections
 // and never paint an old response over a newer product.
 const next=pendingPreview.then(()=>token===seq?renderView(mode,which,token):undefined)
 pendingPreview=next.catch(()=>{})
 return next
}
async function renderView(mode,which,token){
 const p=product()
 const settings=config(p)
 if(!settings.name)settings.name='商品'
 if(!settings.text)settings.text=settings.name
 const form=new FormData()
 form.append('image',p.file,'product')
 form.append('settings',JSON.stringify(settings))
 form.append('shot',which)
 if(p.duration)form.append('duration',p.duration)
 el('loading').hidden=false
 el('loading').textContent=mode==='isolate'?'正在分离商品':'正在生成构图'
 try{
   const r=await request(mode,{method:'POST',body:form})
   const blob=await r.blob()
   if(active!==p||token!==seq)return
   const info=JSON.parse(r.headers.get('X-Isolation'))
   showInfo(info)
   if(mode==='preview'){
     const match=options.categories[r.headers.get('X-Product-Category')]
     el('matched').textContent=(p.category==='auto'?'自动匹配 · ':'')+match+' · '+p.size+'%'
     stage(mode,'构图预览')
     const timeline=JSON.parse(r.headers.get('X-Timeline'))
     shots(timeline,Math.min(which,timeline.length-1))
   }else stage(mode,'商品主体')
   mediaUrl=URL.createObjectURL(blob);el('pic').src=mediaUrl
 }catch(err){
   if(token===seq)throw err
 }finally{if(token===seq)el('loading').hidden=true}
}
listen('back',original)
for(const f of ['cut','inspect'])listen(f,()=>display('isolate'))
for(const f of ['preview','refresh'])listen(f,()=>display('preview'))
listen('saveCut',()=>{
 if(view!=='isolate'||!mediaUrl)return
 const a=document.createElement('a');a.href=mediaUrl;a.download=active.name+'.png';a.click()
})
function changeSubject(p){
 p.info=null;p.subject=0;initialDemo=null
 clearAnalysis();original()
}
el('subject').onchange=()=>{
 if(!active)return
 active.subject=+el('subject').value;initialDemo=null
 safe(()=>display('isolate'))
}
el('auto').onchange=()=>{
 if(!active)return
 active.auto=el('auto').checked;changeSubject(active)
 safe(()=>display('isolate'))
}
listen('cropBtn',()=>{
 selection=null;el('region').hidden=true;el('applyCrop').disabled=true
 el('cropImage').src=product().url;el('crop').showModal()
})
const box=el('cropFrame')
let point
function position(e){
 const b=el('cropImage').getBoundingClientRect()
 return [(e.clientX-b.left)/b.width,(e.clientY-b.top)/b.height].map(n=>Math.max(0,Math.min(1,n)))
}
box.onpointerdown=e=>{if(e.isPrimary){box.setPointerCapture(e.pointerId);point=position(e);e.preventDefault()}}
box.onpointermove=e=>{
 if(!point||!e.isPrimary)return
 const [x,y]=position(e),[u,v]=point
 selection=[Math.min(x,u),Math.min(y,v),Math.max(x,u),Math.max(y,v)]
 const [l,t,r,b]=selection,mask=el('region')
 Object.assign(mask.style,{left:l*100+'%',top:t*100+'%',width:(r-l)*100+'%',height:(b-t)*100+'%'})
 mask.hidden=false;el('applyCrop').disabled=r-l<.025||b-t<.025
}
box.onpointerup=box.onpointercancel=()=>{point=null}
listen('applyCrop',async()=>{
 product().crop=selection
 el('crop').close();changeSubject(active)
 await display('isolate')
})
listen('undoCrop',()=>{product().crop=null;changeSubject(active);return display('isolate')})
function dirty(){
 ++seq;el('loading').hidden=true
 if(view==='preview')el('caption').textContent='设置已更改 · 点击刷新'
}
for(const f of own){
 el(f).oninput=()=>{
   if(!active)return
   active[f]=el(f).value;initialDemo=null
   if(f==='text'){protectText(active);draftHint()}
   if(['name','points','group'].includes(f))scheduleDraft(active)
   if(f==='name')changeSubject(active)
   if(['text','emphasis','name'].includes(f)){stopAudio();active.duration=0}
   if(!['group','points'].includes(f))dirty()
   showList()
 }
}
function selectScene(key){
 if(!Object.hasOwn(options.backgrounds,key))key='studio'
 el('studio').value=key
 el('sceneName').textContent=options.backgrounds[key]
 for(const b of el('scenes').children)b.setAttribute('aria-pressed',b.dataset.scene===key)
}
function addScenes(){
 const short={studio:'经典',willow:'林影',glacier:'冰蓝',kitchen:'暖厨',apricot:'杏色',source:'原片'}
 for(const [key,name] of Object.entries(options.backgrounds)){
   const b=button('',()=>{
     if(el('studio').value===key)return
     const idx=Array.from(el('timeline').children).findIndex(c=>c.classList.contains('selected'))
     selectScene(key)
     if(!active||view==='movie')return
     return display('preview',view==='preview'?Math.max(0,idx):0)
   },'')
   b.dataset.scene=key;b.title=name;b.setAttribute('aria-label',name)
   const img=new Image();img.alt='';img.src='/api/backgrounds/'+key
   b.append(img,node('span',short[key]||name),icon('check'))
   el('scenes').append(b)
 }
 selectScene('studio')
}
for(const f of controls)el(f).oninput=()=>{
 summaries();dirty()
 if(f==='mix'&&active&&view!=='movie'){
   el('story').hidden=true
   safe(()=>display('preview'))
 }
 if(['zh','en','speed','delivery','tone'].includes(f)){for(const p of items)p.duration=0;stopAudio()}
}
const autoDraft=el('autoDraft')
try{autoDraft.checked=localStorage.getItem('studio.autoDraft')==='on'}catch{}
function validTitle(name){
 return name.trim()&&!/^(?:screenshot|screen[ _-]?shot|屏幕截图|截屏|截图|微信图片|codex-clipboard|image(?:[ _.-]|\d|$)|(?:img|dsc|pxl)[ _-]?\d|[\d_-]+$|[a-f0-9]{20,}$)/i.test(name.trim())
}
function protectText(p){
 p.manual=true;p.autoText=false;p.rev=(p.rev||0)+1
}
function draftHint(){
 const p=active
 el('draftHint').textContent=p?.autoText?'已离线生成，请核对。手动编辑后将保留你的文案。':
 autoDraft.checked&&p&&!p.text.trim()&&!validTitle(p.name)?'请把截图文件名改成商品名称，填好后自动生成。':
 '本机离线生成，仅填空稿，已有文案会保留。'
}
let draftQueue=Promise.resolve()
function scheduleDraft(p){
 clearTimeout(p.timer)
 const rev=p.rev=(p.rev||0)+1
 if(p===active)draftHint()
 const ready=()=>autoDraft.checked&&items.includes(p)&&p.rev===rev&&!p.manual&&(!p.text.trim()||p.autoText)&&validTitle(p.name)
 if(!ready())return
 p.timer=setTimeout(()=>{
   draftQueue=draftQueue.then(()=>safe(async()=>{
     if(!ready())return
     const data=await api('draft',{online:false,name:p.name.trim(),points:p.points,group:p.group,style:el('style').selectedIndex})
     if(!ready())return
     p.text=data.text;p.autoText=true;p.duration=0
     if(p===active){
       stopAudio();el('text').value=p.text;el('text').scrollTop=0;dirty();draftHint()
     }
     showList()
   }))
 },400)
}
autoDraft.onchange=()=>{
 try{localStorage.setItem('studio.autoDraft',autoDraft.checked?'on':'off')}catch{}
 items.forEach(scheduleDraft)
}
el('style').onchange=()=>{if(active)scheduleDraft(active)}
async function draft(online){
 const p=product()
 if(!validTitle(p.name)){el('name').focus();throw Error('请先填写实际商品名称，例如红色运动鞋')}
 const rev=p.rev=(p.rev||0)+1
 const style=el('style').selectedIndex
 const data=await api('draft',{online,name:p.name,points:p.points,group:p.group,style,choices:!online})
 if(p!==active||p.rev!==rev)return
 const choices=data.choices||[data.text]
 const tabs=el('versions')
 tabs.replaceChildren()
 el('draftOptions').hidden=choices.length<2
 el('draftTitle').textContent=options.styles[style]+' · 选择一版，采用后仍可编辑'
 let selected=0
 function show(i){
    selected=i
    el('copy').textContent=choices[i]
    Array.from(tabs.children).forEach((b,n)=>{
      b.classList.toggle('selected',n===i)
      b.setAttribute('aria-pressed',n===i)
    })
 }
 choices.forEach((_,i)=>tabs.append(button('版本 '+(i+1),()=>show(i),'')))
 const prior=choices.indexOf(p.text)
 show((prior+1)%choices.length)
 el('adopt').onclick=()=>{
    protectText(p);draftHint();initialDemo=null;p.text=choices[selected];p.duration=0;stopAudio();el('text').value=p.text
    el('text').setSelectionRange(0,0);el('text').scrollTop=0;showList();dirty();el('fields').scrollTop=0
    el('review').close()
 }
 el('review').showModal()
}
listen('draft',()=>draft(false))
listen('online',()=>draft(true))
async function audition(){
 const p=product(),cfg=validate(config(p))
 stopAudio();el('video').pause()
 const tok=voiceSeq
 for(const id of ['listen','listen2'])el(id).disabled=true
 el('duration').textContent='正在生成配音…'
 try{
   const r=await request('voice',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(cfg)})
   const blob=await r.blob()
   if(tok!==voiceSeq||p!==active)return
   p.duration=+r.headers.get('X-Duration');el('duration').textContent='约 '+p.duration.toFixed(1)+' 秒'
   playUrl=URL.createObjectURL(blob);el('player').src=playUrl;el('audioWrap').hidden=false
   await el('player').play().catch(()=>notify('配音已准备好，请点击播放。'))
 }finally{
   for(const id of ['listen','listen2'])el(id).disabled=false
   if(!playUrl)el('duration').textContent='1 – 30 秒'
 }
}
listen('listen',audition);listen('listen2',audition);listen('stopVoice',stopAudio)

async function allTemplates(){
 const saved=await api('templates'),list=el('templateList')
 list.replaceChildren()
 if(!saved.length)list.append(node('p','还没有模板。保存后，可以在其他商品上复用配置。'))
 for(const row of saved){
   const article=node('article')
   const h=node('div',null,'row')
   const title=node('span',row.title)
   h.append(title,button('删除',async()=>{
      if(await ask('删除「'+row.title+'」？','已经生成的视频不受影响。','删除')){
        await api('templates/'+row.id+'/delete',{});await allTemplates()
      }
   },'link neutral'))
   article.append(h,node('p',row.settings.text))
   const tools=node('div',null,'row')
   tools.append(button('仅应用设置',()=>applyTemplate(row,false),'quiet'),button('同时套用文案',()=>applyTemplate(row,true),'soft'))
   article.append(tools);list.append(article)
 }
}
async function templates(){
 el('templateName').value=active?.name||''
 el('templates').showModal()
 await allTemplates()
}
async function applyTemplate(row,copy){
 const p=product(),cfg=row.settings
 if(copy&&!await ask('用模板文案替换当前口播稿？','商品名称保持不变，请核对模板中的品名和卖点。','应用'))return
 for(const f of controls){
   if(flags.includes(f))el(f).checked=cfg[f]
   else if(f==='studio')selectScene(cfg[f]===false?'source':cfg.background||'studio')
   else if(f==='lip_quality')el(f).value=cfg[f]||'natural'
   else if(f==='target_seconds')el(f).value=String(cfg[f]??18)
   else el(f).value=cfg[f]
 }
 el('style').selectedIndex=cfg.draft_style??0
 p.size=cfg.size;p.category=cfg.category;p.auto=cfg.auto
 if(copy){protectText(p);p.text=cfg.text;p.emphasis=cfg.emphasis}
 for(const x of items)x.duration=0
 changeSubject(p);select(p);el('templates').close()
 notify('模板已应用。背景、镜头、配音和导出设置对整批生效。')
 await display('preview')
}
listen('manage',templates);listen('saveTemplate',templates)
listen('templateSubmit',async()=>{
 const name=el('templateName').value.trim()
 if(!name)throw Error('请填写模板名称')
 await api('templates',{title:name,settings:validate(config(product()))});await allTemplates()
 notify('模板已保存在这台服务器上')
})
let polling=false,pageSize=50,jobSnapshot='',workers=0
const statusNames={queued:'排队中',running:'制作中',cancelling:'正在取消',done:'已完成',cancelled:'已取消',failed:'失败'}
async function playMovie(j){
 const row=await api('jobs/'+j.id)
 stopAudio();seq++;stage('movie',j.name)
 el('tasks').close()
 const vid=el('video')
 vid.src='/api/jobs/'+j.id+'/video'
 const report=row.report||{}
 if(report.timeline?.length)shots(report.timeline,0,true)
 if(report.fps)el('spec').textContent=(report.height===1920?'1080p':'720p')+' · '+report.fps+' 帧'
 vid.ontimeupdate=()=>{
   if(view!=='movie'||!report.timeline?.length)return
   const index=report.timeline.findIndex(s=>s.end>vid.currentTime)
   if(index>=0&&!el('timeline').children[index]?.classList.contains('selected'))shots(report.timeline,index,true)
 }
 el('stage').scrollIntoView({block:'nearest'})
 await vid.play().catch(()=>{})
}
async function action(j,suffix){
 await api('jobs/'+j.id+'/'+suffix,{})
 jobSnapshot='';await poll()
}
function buildRows(rows){
 const list=el('jobs'),expanded=Array.from(list.querySelectorAll('details[open]')).map(e=>e.dataset.key)
 list.replaceChildren()
 if(!rows.length)list.append(node('p','生成任务和完成的视频会出现在这里。'))
 for(const j of rows){
   const box=node('article')
   const head=node('div',null,'row')
   head.append(node('span',j.name),node('strong',statusNames[j.state],j.state))
   box.append(head,node('small',new Date(j.created*1000).toLocaleString('zh-CN')+' · '+(j.state==='done'?('用时 '+j.elapsed+' 秒'):j.message)))
   const buttons=node('div',null,'buttons')
   if(j.state==='done'){
     const link=node('a','下载','soft');link.href='/api/jobs/'+j.id+'/video?download=true'
     buttons.append(button('播放',()=>playMovie(j),'primary'),link)
     const d=node('details');d.dataset.key=j.id;d.append(node('summary','查看分镜和提取记录'))
     const text=node('p','读取中…');d.append(text)
     d.ontoggle=()=>{if(d.open)safe(async()=>{
       const {report}=await api('jobs/'+j.id)
       const m=report.mouth
       const face=m?.model&&Number.isInteger(m.linkedFrames)?
         '口型 '+(m.model==='mixed'?'按镜头切换':m.model.split('_').pop())+' · 面部联动 '+m.linkedFrames+' 帧 · 快速发音保护 '+m.protectedFrames+' 帧 · 补间 '+m.tweens+' 帧'+
          (m.oralFrames?' · 口腔细化 '+m.oralFrames+' 帧':'')+
          (Number.isInteger(m.meshFrames)?' · 网格贴合 '+m.meshFrames+' 帧':'')+
          (m.textureAdjustedFrames?' · 唇峰微调 '+m.textureAdjustedFrames+' 帧':'')+
          (Number.isInteger(m.contactFrames)?' · 预判收口 '+m.contactFrames+' 帧':'')+
          (m.restMeshFrames?' · 闭唇参考 '+m.restMeshFrames+' 帧':'')+
          (m.fitFallbackFrames?' · 常规融合 '+m.fitFallbackFrames+' 帧':''):''
       text.textContent=[report.isolation?.review?'存在相近主体或遮挡，建议核对成片。':'',face,
        options.backgrounds[report.background],
        ...(report.timeline||[]).map((q,i)=>{
          const s=m?.shots?.[i]
          const why={wide:'远景',close:'近景',profile:'大幅侧转',manual:'手动选择',fast:'快速模式'}[s?.reason]
          const kind=s?(s.model?' · 口型 '+s.model.split('_').pop()+(why?'（'+why+'）':''):' · 暂停口型'):''
          const fit=s?.model&&Number.isInteger(s.meshFrames)?' · 贴合 '+s.meshFrames+' 帧':''
          return q.start+' – '+q.end+' 秒　'+q.label+kind+fit+' · '+q.phrase
        })].filter(Boolean).join('\n')||'该任务无分镜记录'
       text.style.whiteSpace='pre-line'
     })}
     box.append(d);d.open=expanded.includes(j.id)
   }else if(['failed','cancelled'].includes(j.state)){
     buttons.append(button('重试',()=>action(j,'retry'),'soft'))
   }else{
     const bar=node('progress');bar.max=100;bar.value=j.progress;box.append(bar)
     if(j.state!=='cancelling')buttons.append(button('取消任务',async()=>{
       if(await ask('取消「'+j.name+'」？','已经完成的视频不受影响。取消后可在任务列表中重试。','取消任务'))await action(j,'cancel')
     }))
   }
   buttons.append(button(j.pinned?'取消保留':'保留',()=>action(j,'pin?value='+(!j.pinned)),j.pinned?'soft':'quiet'))
   box.append(buttons);list.append(box)
 }
 el('loadMore').hidden=rows.length<pageSize||pageSize>=500
}
async function poll(){
 if(polling)return
 polling=true
 try{
   const rows=await api('jobs?limit='+pageSize)
   workers=rows.filter(r=>['running','queued','cancelling'].includes(r.state)).length
   el('total').textContent=workers+' 条任务待完成'
   el('count').textContent=workers;el('queuePeek').hidden=!workers
   if(workers){
     const current=rows[0]
     el('progressName').textContent=current.name+' · '+current.progress+'%'
     el('progress').value=current.progress
   }
   el('status').textContent='本地 CPU 已连接';el('status').classList.remove('bad')
   const snapshot=JSON.stringify(rows)
   if(snapshot!==jobSnapshot){buildRows(rows);jobSnapshot=snapshot}
 }catch(e){el('status').textContent='服务连接中断';el('status').classList.add('bad')}
 finally{polling=false}
}
async function queue(){
 if(!el('tasks').open)el('tasks').showModal()
 await poll()
}
listen('loadMore',async()=>{pageSize=Math.min(500,pageSize+50);await poll()})
listen('queue',queue);listen('taskPeek',queue)
let historySeq=0,historyKeys=[]
async function history(){
 const token=++historySeq
 el('confirmClean').disabled=true
 const r=await api('history/preview?scope='+el('scope').value+'&days='+el('days').value)
 if(token!==historySeq)return
 historyKeys=r.keys
 el('estimate').textContent=historyKeys.length?'将移除 '+historyKeys.length+' 条记录，约 '+(r.bytes/1048576).toFixed(1)+' MB。此操作无法撤销。':'没有符合条件的记录。'
 el('confirmClean').disabled=!historyKeys.length
}
listen('cleanup',async()=>{
 el('scope').value='unsuccessful';el('days').value='7'
 el('clean').showModal();await history()
})
for(const f of ['days','scope'])el(f).onchange=()=>safe(history)
listen('confirmClean',async()=>{
 if(!historyKeys.length)return
 el('confirmClean').disabled=true
 const r=await api('history/remove',{keys:historyKeys})
 el('clean').close();notify('已清理 '+r.deleted.length+' 条记录')
 await poll()
})
listen('go',async()=>{
 if(!items.length||lock)return
 const batch=items.map(p=>({file:p.file,settings:validate(config(p))}))
 if(batch.length>1&&!await ask('生成 '+batch.length+' 条视频？','每件商品使用自己的文案和图片，共用所选背景、动作、配音与导出设置。','加入队列'))return
 lock=true;summaries()
 let sent=0
 try{
   for(const p of batch){
     const form=new FormData();form.append('image',p.file,'product');form.append('settings',JSON.stringify(p.settings))
     await request('jobs',{method:'POST',body:form});sent++
   }
   await queue()
 }catch(e){throw Error('已提交 '+sent+' 条。'+e.message)}
 finally{lock=false;summaries()}
})
async function init(){
 options=await api('options')
 for(const [target,dict] of [['category',options.categories],['delivery',options.deliveries],['motion',options.motions]]){
   for(const [k,v] of Object.entries(dict))el(target).add(new Option(v,k))
 }
 for(const [title,keys] of Object.entries(options.mix_groups)){
   const group=document.createElement('optgroup')
   group.label=title
   for(const key of keys)group.append(new Option(options.labels[key]||key,key))
   el('mix').append(group)
 }
 el('mix').value=options.default_mix
 options.styles.forEach(t=>el('style').add(new Option(t,t)))
 el('styleCount').textContent=options.styles.length+' 种风格 · 每种 '+options.draft_variants+' 版'
 addScenes()
 el('online').hidden=!options.deepseek
 for(const [k,name] of Object.entries(options.examples)){
   const b=button('',()=>example(k),'');b.title=name
   const img=new Image();img.src='/examples/'+k;img.alt=name;b.append(img);el('examples').append(b)
 }
 poll();setInterval(()=>{if(!document.hidden)poll()},2400)
 tab('script')
 const demo=await example('shoe')
 if(items.length===1&&active===demo)initialDemo=demo
}
safe(init)
