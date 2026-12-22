from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 browser=p.chromium.launch(channel='msedge',headless=True)
 page=browser.new_page()
 errors=[]
 page.on("pageerror",lambda err:errors.append(str(err)))
 page.goto(Path("index.html").resolve().as_uri())
 assert page.locator("nav button").count()==5
 for i in range(5):
  page.locator('nav button').nth(i).click()
  page.wait_for_function('''()=>Array.from(document.images).every(im=>im.naturalWidth>0)&&Array.from(document.querySelectorAll("video")).every(v=>v.readyState>=1)''',timeout=8000)
  page.locator('#jump button').last.click()
  page.wait_for_function('''()=>!document.querySelector('#now').seeking&&!document.querySelector('#old').seeking''')
  before=page.eval_on_selector('#now','e=>e.currentTime')
  page.keyboard.press('ArrowRight')
  times=page.eval_on_selector_all("video","vs=>vs.map(v=>v.currentTime)")
  assert all(abs(t-before-.02)<.002 for t in times)
  print(i,before,times)
 page.locator('#speed button').first.click()
 page.locator('#jump button').nth(2).click()
 page.wait_for_function('''()=>Array.from(document.querySelectorAll("video")).every(v=>!v.paused&&v.playbackRate==.25)''',timeout=8000)
 assert not errors,errors
 browser.close()
