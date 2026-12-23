"""Exercise the packaged Qt controls and render a short clip into a temporary folder."""
from studio import *
import tempfile,time
app=QApplication([]);app.setStyle('Fusion');app.setPalette(app.style().standardPalette());app.setStyleSheet(CSS)
window=Studio()
window.resize(1160,860)
window.show()
app.processEvents()
for i,(button,_) in enumerate(window.tabs):
    button.click()
    assert window.pages.currentIndex()==i
    assert sum(x.isChecked() for x,_ in window.tabs)==1
window.select(0)
window.stills[2].click()
assert window.shot.text()=='商品特写'
window.prev.click();window.next.click()
assert window.shot.text()=='商品特写'
window.clear.click()
assert window.photo is None
window.go.click()
assert window.pages.currentIndex()==1
window.demo()
window.source.setCurrentIndex(1)
window.go.click()
assert window.pages.currentIndex()==2
window.device.setCurrentIndex(1)
with tempfile.TemporaryDirectory() as tmp:
    window.out=tmp
    sample=Path(tmp)/'sound.wav'
    subprocess.run([str(FF),'-v','error','-f','lavfi','-i','sine=frequency=330:duration=1.1',str(sample)],check=True,creationflags=0x08000000)
    window.audioPath.setText(str(sample))
    window.go.click()
    assert window.job and not window.go.isEnabled()
    while window.job:
        app.processEvents()
        time.sleep(.02)
    assert window.last and window.play.isVisible(),window.status.text()
    cap=cv.VideoCapture(str(window.last))
    print(window.currentConfig['backend'],[cap.get(k) for k in (3,4,5,7)])
    stats=[cap.get(k) for k in (3,4,5,7)]
    cap.release()
    assert stats==[1080,1920,50,55],stats
window.close()
print('OK')
