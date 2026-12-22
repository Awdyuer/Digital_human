from pathlib import Path
import shutil,zipfile
root=Path(__file__).resolve().parents[1]
d=root.parent.parent/'.offline/kokoro-int8-multi-lang-v1_1'
a=root/'assets/tts'
a.mkdir(exist_ok=True)
for name in ['model.int8.onnx','tokens.txt','lexicon-zh.txt','lexicon-us-en.txt','number-zh.fst','date-zh.fst','phone-zh.fst','LICENSE']:
 shutil.copyfile(d/name,a/name)
v=(d/'voices.bin').read_bytes()
n=510*256*4
assert len(v)==103*n
# Preserve the selected original voice offsets.
(a/'voices.bin').write_bytes(b''.join(v[i*n:(i+1)*n] if i in (0,1,11,17) else bytes(n) for i in range(103)))


# American English product terms omitted by the bundled vocabulary.
extra={
 'earbuds':'ˈ ɪ ɹ b ˌ ʌ d z','airpods':'ˈ ɛ ɹ p ˌ ɑ d z','airpod':'ˈ ɛ ɹ p ˌ ɑ d',
 'iphone':'ˈ I f ˌ O n','ipad':'ˈ I p ˌ æ d','tiktok':'t ˈ ɪ k t ˌ ɑ k',
 'shopee':'ʃ ˈ ɑ p i','wifi':'w ˈ I f ˌ I','smartwatch':'s m ˈ ɑ ɹ t w ˌ ɑ ʧ',
 'powerbank':'p ˈ a ʊ ə ɹ b ˌ æ ŋ k','xiaoyu':'ʃ ˈ i a O j ˈ u',
 'smartphones':'s m ˈ ɑ ɹ t f ˌ O n z','unboxing':'ʌ n b ˈ ɑ k s ɪ ŋ',
 'chatgpt':'ʧ ˈ æ t ʤ ˈ i p ˈ i t ˈ i','deepseek':'d ˈ i p s ˌ i k'
}
p=a/'lexicon-us-en.txt'
content=p.read_text(encoding='utf8')
existing={line.split()[0] for line in content.splitlines() if line.strip()}
tokens={line.rsplit(' ',1)[0] for line in (a/'tokens.txt').read_text(encoding='utf8').splitlines()}
with p.open('a',encoding='utf8') as out:
 for word,phonemes in extra.items():
  if word not in existing:
   assert not set(phonemes.split())-tokens,word
   out.write(word+' '+phonemes+'\n')

# Add missing regular plural forms for shop and demo scripts.
base={line.split()[0]:line.split()[1:] for line in content.splitlines() if line.strip()}
with p.open('a',encoding='utf8') as out:
 for stem in 'detail product earphone headset device phone speaker cable charger size brand model style design order discount offer price bag handle toothbrush light panel shopper brush fit runner case laptop bottle chair backpack pocket store headphone pair gift deal sale set set-up watch battery item feature accessory benefit review customer'.split():
  parts=base.get(stem)
  if not parts:continue
  word=stem[:-1]+'ies' if stem.endswith('y') else stem+('es' if stem.endswith(('ch','sh','s','x')) else 's')
  if word in existing:continue
  tail=parts[-1]
  ending='ᵻ z' if tail in ['s','z','ʃ','ʒ','ʧ','ʤ'] else 's' if tail in ['p','t','k','θ','f'] else 'z'
  out.write(word+' '+' '.join(parts)+' '+ending+'\n')
  existing.add(word)
