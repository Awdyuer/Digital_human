from tokenizers import Tokenizer
from pathlib import Path
import numpy as np,onnxruntime as ort,shutil,struct
from PIL import Image
groups=[
'牙刷:manual toothbrush|电动牙刷:electric toothbrush|牙膏:tube of toothpaste|梳子:hair comb|剃须刀:razor|吹风机:hair dryer|毛巾:towel|香皂:bar of soap|洗发水:shampoo bottle|香水:perfume bottle|面霜:cream jar|口红:lipstick|粉底液:foundation makeup|水杯:cup|保温杯:thermos|玻璃杯:drinking glass|水瓶:water bottle|奶泡器:milk frother|茶壶:teapot|碗:bowl|平底锅:frying pan|筷子:chopsticks|勺子:spoon|菜刀:kitchen knife|雨伞:umbrella|笔记本:notebook|钢笔:pen|文具盒:pencil case|眼镜:eyeglasses|手表:wristwatch|戒指:ring|项链:necklace|运动鞋:sneakers|背包:backpack|手提包:handbag|上衣:shirt|连衣裙:dress|帽子:hat|手机:smartphone|手机壳:phone case|耳机:headphones|无线耳机:wireless earbuds|充电器:charger|键盘:keyboard|鼠标:computer mouse|相机:camera|音箱:speaker|椅套:stretch fabric office chair seat cover|椅套:colorful slipcover on a computer chair seat|办公椅:office swivel chair|折叠椅:folding camping chair|折叠椅:portable folding outdoor chair|太阳能灯:solar panel with outdoor LED floodlight|太阳能灯:solar powered garden light|投光灯:LED floodlight|坐垫:chair seat cushion|沙发套:sofa slipcover|沙发:sofa|桌子:table|收纳架:storage shelf|帐篷:camping tent|睡袋:sleeping bag|露营灯:camping lantern|手电筒:flashlight|落地灯:floor lamp|灯泡:light bulb|充电宝:power bank|手机支架:mobile phone stand|手机膜:screen protector|耳机盒:earbud case|台灯:desk lamp|风扇:fan|剪刀:scissors|玩具:toy|纸盒:cardboard box|零食:snack food|水果:fruit|其他:unidentified object',
'纯色:solid plain color|双色:two contrasting colors|多色:multicolored rainbow|花纹:floral pattern',
'横纹:a ribbed grip with raised lines|光滑:a plain smooth handle|无:object without handle']
t=Tokenizer.from_file('build/tokenizer.json')
t.no_padding()
s=ort.InferenceSession('build/text_model_quantized.onnx')
def unit(v):return v/np.linalg.norm(v)
v=ort.InferenceSession('build/vision_model_quantized.onnx')
im=Image.open('tests/assets/Toothbrush.png').convert('RGB').resize((224,224))
a=((np.asarray(im)/255-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]).transpose(2,0,1)
q=unit(v.run(None,{'pixel_values':a[None].astype('f')})[0][0])
with open('assets/items.bin','wb') as out:
 for i,group in enumerate(groups):
  pairs=group.split('|')
  out.write(struct.pack('>i',len(pairs)))
  scores=[]
  for pair in pairs:
   name,en=pair.split(':')
   vectors=[]
   for prompt in (['a photo of a ','a product photo of a '] if i==0 else ['a photo of an object with ']):
    ids=t.encode(prompt+en+'.').ids
    vectors.append(unit(s.run(None,{'input_ids':np.array([ids],np.int64)})[0][0]))
   vec=unit(np.mean(vectors,axis=0))
   scores.append((round(float(vec@q),4),name))
   b=name.encode()
   out.write(struct.pack('>H',len(b))+b+vec.astype('>f4').tobytes())
  print(sorted(scores,reverse=True)[:5])
shutil.copyfile('build/vision_model_quantized.onnx','assets/clip.onnx')
shutil.copyfile('build/u2netp.onnx','assets/u2netp.onnx')
