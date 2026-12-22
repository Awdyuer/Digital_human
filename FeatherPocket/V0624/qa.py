from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 b=p.chromium.launch(channel="msedge",headless=True)
 a=b.new_page(viewport={"width":1040,"height":760})
 a.goto(Path("index.html").resolve().as_uri())
 for i,key in enumerate(['shoe','solar','chair','brush','earbuds']):
  a.locator('nav button').nth(i).click()
  a.wait_for_function('()=>[...document.images].every(x=>x.complete&&x.naturalWidth)')
  a.locator('section').screenshot(path='results/'+key+'.jpg',quality=94)
  a.locator('figure div').last.click()
  assert a.locator('img').last.evaluate('im=>im.style.transform')=='scale(3)'
  a.locator('figure div').last.click()
 for i in range(4):a.locator('article button').nth(i).click()
 b.close()
