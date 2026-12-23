from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page()
    page.set_default_timeout(6000)
    page.goto((Path('WindowsV031')/'样片预览.html').resolve().as_uri())
    assert page.locator('#list button').count()==5
    for i in range(5):
        page.locator('#list button').nth(i).click()
        page.wait_for_function('video.readyState>=2 && document.getElementById("strip").naturalWidth>0')
        page.click('#next')
        page.wait_for_function('video.currentTime>0')
        print(i,page.evaluate('[video.videoWidth,video.videoHeight,video.duration]'))
    browser.close()
