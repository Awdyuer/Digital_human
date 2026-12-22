import json,struct,shutil,hashlib
from pathlib import Path
model=Path('build/model_int8.onnx')
assert hashlib.sha256(model.read_bytes()).hexdigest()=='41834041ab1b29eff9fc592f1a29a1844133aea35832ea9fa91682be13016100'
shutil.copyfile(model,'assets/qwen.onnx')
b=list(range(33,127))+list(range(161,173))+list(range(174,256))
inv={chr(x):x for x in b}
for i,x in enumerate(sorted(set(range(256))-set(b))): inv[chr(256+i)]=x
v=json.loads(Path('build/vocab.json').read_text('utf8'))
with open('assets/qwen.vocab','wb') as f:
 f.write(struct.pack('>I',len(v)))
 for i,(t,n) in enumerate(sorted(v.items(),key=lambda x:x[1])):
  assert i==n
  a=bytes(inv[c] for c in t)
  f.write(struct.pack('>H',len(a))+a)
print(len(v))
