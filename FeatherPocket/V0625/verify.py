import av, numpy as np, zipfile,wave,hashlib
from pathlib import Path
base=Path('results')
hashes=set()
for name in ['Chinese','Maple','Sol','Bilingual','numbers']:
 with wave.open(str(base/(name+'.wav'))) as f:
  assert f.getnchannels()==1 and f.getframerate()==24000 and f.getsampwidth()==2
  data=f.readframes(f.getnframes());hashes.add(hashlib.sha256(data).hexdigest())
  y=np.frombuffer(data,'<i2').astype(float)/32768.
  duration=len(y)/24000
  assert 1<=duration<=30 and .001<np.std(y)<.5
  if name=='Bilingual':target=duration
  print(name,round(duration,3),round(np.std(y),3),round(abs(y).max(),4))
assert len(hashes)==5
with av.open(str(base/'Bilingual.mp4')) as c:
 v=c.streams.video[0];v.thread_type="AUTO"
 times=[x.time for x in c.decode(video=0)]
 assert len(times)==v.frames and np.max(abs(np.diff(times)-.02))<.0001
 assert abs(len(times)/50-target)<.05
 print(v.width,v.height,v.average_rate,len(times))
with av.open(str(base/'Bilingual.mp4')) as c:
 s=c.streams.audio[0]
 assert abs(sum(f.samples for f in c.decode(audio=0))/s.rate-target)<.09
with zipfile.ZipFile(next(Path('.').glob('*.apk'))) as z:
 assert not z.testzip()
 assert z.read('assets/tts/lexicon-us-en.txt')==Path('assets/tts/lexicon-us-en.txt').read_bytes()
 v=z.read('assets/tts/voices.bin');n=510*256*4
 assert [i for i in range(103) if v[i*n:(i+1)*n]!=bytes(n)]==[0,1,11,17]
assert 'INSTRUMENTATION_CODE: -1' in Path('test.log').read_text(encoding='utf-8-sig')
print('verified')
