from pathlib import Path
import numpy as np
names=['自然讲解','左右展示','近景推荐','卖点拆解','活力开场','下单引导']
notes=['首帧对准唇部。11.96 秒切入托掌，避开快速低头。','开场直接托掌。18.88 秒进入侧身回眸，大角度时唇边还有些柔。','可重点看 3.48 秒递掌和 15.60 秒低头。近景能看清唇边，闭口时纹理仍较平滑。','6.72 秒和 15.60 秒切到较远的机位。面部清晰度随底片变化。','6.76 秒轻移迎宾复用了原片出错的动作。15.64 秒改为稳定托掌。','3.48 秒前倾，18.88 秒下方引导。远景面部细节偏软。']
html="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>带货精灵 · 口型复核</title>
<style>body{margin:auto;max-width:1080px;padding:4vw;background:#f2f5f6;color:#163631;font:17px/1.65 system-ui}article{display:grid;grid-template-columns:25% 1fr;gap:3%;background:white;padding:2%;border-radius:20px;margin-bottom:24px}img,video{width:100%;border-radius:12px}h2{margin:0}small{color:#436660}a{color:#006759}@media(max-width:650px){article{display:block}video{max-height:56vh}}</style>
<h1>带货精灵 · 口型复核</h1><p>V0.6.19　/　安卓模拟器　/　720 × 1280　/　25 帧每秒</p>
<article><video src="fixed.mp4" controls playsinline preload="metadata"></video><div><h2>原片复测 · 11.96 秒</h2><p>原音轨保持不变。用安卓重新生成口型，局部回填到原视频。上排为原片，下排为修复版。</p><a href="before_after.jpg"><img src="before_after.jpg"></a></div></article>
<h2>六套自动组合</h2><p>同一段红色帆布鞋文案分两批合成配音，默认语速 1.2×，每条 22.28 秒。每列对应一段动作，四行依次为切入、中间、侧转最大和相对横移比例最大的帧。点图可放大。</p>
<p>横移按嘴角中点相对鼻底的位置与原底片比较，包含正常说话和检测误差，只用于排查异常。每条统计 513 帧，另有 44 帧商品特写。</p>"""
for m in range(6):
 e=np.loadtxt(f'results/e{m}.csv',delimiter=',');assert e.shape==(513,6) and np.isfinite(e).all()
 median,p95=np.percentile(abs(e[:,3]),[50,95]);print(m,median,p95)
 html+=f'<article><video controls playsinline preload="metadata" src="results/mix{m}.mp4"></video><div><h2>0{m+1}　{names[m]}</h2><p>{notes[m]}</p><a href="results/r{m}.jpg"><img src="results/r{m}.jpg"></a><small>横移中位数 {median:.2f} 像素　·　95% 不超过 {p95:.2f} 像素</small></div></article>'
Path('index.html').write_text(html+'</html>',encoding='utf8')
