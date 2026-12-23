from pathlib import Path
import shutil,sys,subprocess
src=Path(__file__).resolve().parent
dst=src/'WindowsV031'
app=dst/'app'
rt=dst/'runtime'
py=Path(sys.base_prefix);lib=py/'Lib';site=lib/'site-packages'
def copy(s,t):
    if s.is_dir():
        shutil.copytree(s,t,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','test','tests','*.lib','*.pdb','*.pyi','.git'))
    else:
        t.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(s,t)
if '--code' not in sys.argv:
    for pat in ('python*.dll','python.exe','pythonw.exe','vcruntime*.dll','LICENSE.txt','DLLs'):
        for p in py.glob(pat):copy(p,rt/p.name)
    for p in lib.iterdir():
        if p.name not in ['site-packages','test','idlelib','tkinter','turtledemo','ensurepip','__pycache__','venv']:copy(p,rt/'Lib'/p.name)
    for pkg in ['cv2','PIL','numpy','numpy.libs','shiboken6' ]:
        copy(site/pkg,rt/'pkgs'/pkg)
    copy(src.parent/'.offline/kokoro-env/Lib/site-packages/sherpa_onnx',rt/'pkgs/sherpa_onnx')
    copy(src/'gpu_deps/onnxruntime',rt/'pkgs/onnxruntime')
    for license_dir in (src/'gpu_deps').glob('*.dist-info'):
        copy(license_dir,rt/'pkgs'/license_dir.name)
    qt=site/'PySide6'
    for pat in ['*.py','support','QtCore.pyd','QtGui.pyd','QtWidgets.pyd','pyside6.abi3.dll','Qt6Core.dll','Qt6Gui.dll','Qt6Widgets.dll','msvcp*.dll','vcruntime*.dll','plugins/platforms','plugins/imageformats','plugins/styles','plugins/iconengines','Qt6Svg.dll']:
        for p in qt.glob(pat):copy(p,rt/'pkgs/PySide6'/p.relative_to(qt))
    (rt/'python311._pth').write_text('.\nLib\nDLLs\npkgs\n../app\n')
    root=src.parent/'FeatherPocket/V0626/assets'
    for pat in ['action*.bin','rest*.bin','matte*.bin','track*.bin','warp*.bin','lip*.dat','frontal.jpg','studio.png','pose*.jpg','feather*.onnx','ocr*','u2netp.onnx','tts','*.txt']:
        for p in root.glob(pat):copy(p,app/'assets'/p.name)
    copy(src.parent/'FeatherPocket/V0624/results/new/shoe.png',app/'shoe.png')
    copy(next((src/'gpu_deps/imageio_ffmpeg/binaries').glob('*.exe')),app/'ffmpeg.exe')
    copy(src.parent/'FeatherPocket/V0626/assets/floor.png',app/'assets/floor.png')
    for product in (src.parent/'FeatherPocket/V0624/results/new').glob('*.png'):
        copy(product,app/'examples'/product.name)
copy(src/'hands03.npy',app/'hands03.npy')
copy(src/'lip_detail03.onnx',app/'assets/lip_detail.onnx')
for name in ('engine.py','compose.py','speech.py','studio.py','writing.py','cloud.py','batch.py','accelerate.py','contact.py','aqua.py'):
    if (src/name).exists():copy(src/name,app/name)
if (src/'README.md').exists():copy(src/'README.md',dst/'使用说明.md')
if (src/'Launcher.cs').exists():
    subprocess.run([r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo','/target:winexe','/codepage:65001','/out:'+str(dst/'带货精灵.exe'),str(src/'Launcher.cs')],check=True)
