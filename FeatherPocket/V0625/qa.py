from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 t=b.new_page()
 t.goto(Path('index.html').resolve().as_uri())
 t.wait_for_function('()=>[...document.querySelectorAll("audio,video")].every(x=>x.duration>1)')
 for i in range(5):
  t.locator('audio,video').nth(i).evaluate('(x)=>x.play()')
  assert t.evaluate('[...document.querySelectorAll("audio,video")].filter(x=>!x.paused).length')==1
 t.locator('video').evaluate('(x)=>{x.pause();x.currentTime=4.5}')
 t.wait_for_function('()=>!document.querySelector("video").seeking')
 t.locator('video').screenshot(path='results/preview.jpg')
 b.close()
