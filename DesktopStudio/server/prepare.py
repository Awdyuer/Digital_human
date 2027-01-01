"""Assemble Server 2.0 separately. Leave earlier installations untouched."""
from pathlib import Path
import json
import shutil
import os
from tempfile import NamedTemporaryFile
import sys
import hashlib
import numpy as np

def publish(source,target):
    # Docker can be reading a mounted action while a developer updates
    # just the UI. Never truncate the live binary in place.
    if target.is_file():
        if (source.stat().st_mtime_ns==target.stat().st_mtime_ns and
            source.stat().st_size==target.stat().st_size):
            return
    with NamedTemporaryFile(dir=target.parent,prefix='.refresh-',delete=False) as tmp:
        pending=Path(tmp.name)
    try:
        shutil.copy2(source,pending)
        os.replace(pending,target)
    finally:
        pending.unlink(missing_ok=True)


here = Path(__file__).resolve().parent
src = here.parent
# The geometry-only experiment never overwrites a shipping installation.
geometry_only='--geometry-only' in sys.argv
dest = src/'review20'/'geometry-only' if geometry_only else src/'ServerV20'
pack = src/'WindowsV031/app'
cache = src/'review12/pack'
manifest = cache/'actions12.json'
sources = src.parent/'小羽_脸部基准重制/候选底片'
if '--rebuild' in sys.argv or not manifest.exists():
    from build_actions import build
    build()
records = json.loads(manifest.read_text('utf8'))
assert set(records)=={'7','8','9','10'}
dest.mkdir(exist_ok=True,parents=True)
for name in ('assets','examples'):
    if not (dest/name).exists():
        shutil.copytree(pack/name,dest/name)
from backdrops import PLATES
for code in PLATES:
    publish(here/'backgrounds'/f'{code}.png',dest/'assets'/f'set-{code}.png')
for name in ('engine.py','speech.py','compose.py','contact.py','accelerate.py','writing.py','cloud.py'):
    publish(src/name,dest/name)
for name in ('lama256.onnx','fastsam-s.onnx','yolo11n-seg.onnx','LaMa-LICENSE.txt','InstanceModels.txt','AGPL-3.0.txt'):
    model = src.parent/'FeatherPocket/V0625/assets'/name
    if model.stat().st_size<1024 and name.endswith('.onnx'):
        raise ValueError(f'Model weights missing: {name}')
    target = dest/'assets'/name
    if not target.exists() or target.stat().st_mtime_ns!=model.stat().st_mtime_ns or target.stat().st_size!=model.stat().st_size:
        publish(model,target)
publish(src/'lip_detail03.onnx',dest/'assets/lip_detail.onnx')
train=src/'review18/training'
training20=src/'review20/training'
def verified(name,report,train=train):
    file=train/name
    expected=json.loads((train/report).read_text('utf8'))['sha256']
    if hashlib.sha256(file.read_bytes()).hexdigest()!=expected:
        raise ValueError(f'口型权重校验失败 {name}')
    publish(file,dest/'assets'/name)
verified('mouth_meter.onnx','meter.json')
verified('enamel.onnx','enamel.json')
verified('lip_points.onnx','detector.json',training20)
decoder=train if geometry_only else training20
calibration=training20/'calibration'
if not geometry_only and (calibration/'training.json').is_file():
    sys.path.insert(0,str(here/'training'))
    from geometry20 import accept_calibration
    report=json.loads((calibration/'training.json').read_bytes())
    if (report.get('parent')!=hashlib.sha256((training20/'feathertalk_256.pth').read_bytes()).hexdigest()
            or not report.get('selected') or report['onnx_max_abs']>=.001
            or not accept_calibration(report['selected_val'],report['initial_val'])):
        raise ValueError('校准权重与当前训练结果不匹配，请重新执行 train20.py --refine')
    decoder=calibration
verified('feathertalk_256.onnx','training.json',decoder)
for weights in ('feathertalk_192.onnx','kokoro_timing.onnx'):
    model=src/'review15'/weights
    if weights=='feathertalk_192.onnx':
        model=(model.parent/'sharp' if '--baseline' in sys.argv else src/'review16'/'temporal')/weights
    if not model.is_file() or model.stat().st_size<1000000:
        raise RuntimeError(f'先按 server/training 说明生成 {weights}')
    publish(model,dest/'assets'/weights)
hands = np.load(src/'hands03.npy').astype('f')
for a,record in records.items():
    file = sources/record['file']
    if file.exists() and hashlib.sha256(file.read_bytes()).hexdigest()!=record['sha256']:
        raise ValueError(f'底片已变更，请重新执行 prepare.py --rebuild：{file}')
    points = np.load(cache/f'hands{a}.npy')
    assert points.shape==(240,2,21,2) and np.isfinite(points).all()
    assert (points[:,:,0,0]>0).all()
    hands[int(a)] = points
    for name in (f'action{a}.bin',f'matte{a}.bin',f'warp{a}.bin',f'rest{a}.bin',
                 f'lip{a}.dat',f'pose{a}.jpg',f'eyes{a}.npy'):
        publish(cache/name,dest/'assets'/name)
with NamedTemporaryFile(dir=dest,suffix='.npy',delete=False) as tmp:
    np.save(tmp,hands)
try:publish(Path(tmp.name),dest/'hands03.npy')
finally:Path(tmp.name).unlink(missing_ok=True)
for name in ('actions12.json','blink12.npz'):
    publish(cache/name,dest/'assets'/name)
from build_faces import build as build_faces, meshes, ACTIONS
tracks=build_faces(dest/'assets',force='--rebuild' in sys.argv)
for a in ACTIONS:
    publish(tracks/f'face{a}.npy',dest/'assets'/f'face{a}.npy')
publish(tracks/'faces.json',dest/'assets'/'faces.json')
mesh=meshes(dest/'assets',force='--rebuild' in sys.argv)
for a in ACTIONS:
    publish(mesh/f'mesh{a}.npy',dest/'assets'/f'mesh{a}.npy')
publish(mesh/'meshes.json',dest/'assets'/'meshes.json')
for name in ('service.py','direction.py','lips.py','gestures.py','support.py','shadow.py','speaker.py','start.cmd',
             'index.html','studio.js','studio.css','README.md','requirements.txt','Dockerfile','compose.yaml','.dockerignore'):
    publish(here/name,dest/name)
for module in here.glob('*.py'):
    if module.name not in ('prepare.py','build_actions.py','build_faces.py') and not module.name.startswith('test_'):
        publish(module,dest/module.name)
print(dest)
