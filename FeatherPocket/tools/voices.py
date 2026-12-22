from pathlib import Path
import shutil,zipfile
root=Path(__file__).resolve().parents[1]
d=root.parent/'.offline/kokoro-int8-multi-lang-v1_1'
a=root/'assets/tts'
a.mkdir(exist_ok=True)
for name in ['model.int8.onnx','tokens.txt','lexicon-zh.txt','lexicon-us-en.txt','number-zh.fst','date-zh.fst','phone-zh.fst','LICENSE']:
 shutil.copyfile(d/name,a/name)
v=(d/'voices.bin').read_bytes()
n=510*256*4
assert len(v)==103*n
# Preserve the selected original voice offsets.
(a/'voices.bin').write_bytes(b''.join(v[i*n:(i+1)*n] if i in (11,17) else bytes(n) for i in range(103)))

