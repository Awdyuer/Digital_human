from pathlib import Path
import cv2 as cv,numpy as np,json
rows=[]
for key,name,note in [('shoe','红色帆布鞋','留意鞋口内部、鞋舌旁的杂点与鞋底轮廓。'),('solar','太阳能灯','查看面板的上沿与右侧。广告遮住的区域没有真实原图信息。'),('chair','折叠椅','观察黑色支架是否连续，支架之间是否仍然透空。'),('brush','薄荷绿牙刷','白底原始商品图。切换深色背景，查看白色刷毛。'),('earbuds','蓝牙耳机','观察白色充电盒与盒盖边界，以及左右耳塞。')]:
 row=[key,name,note,next(Path('check/assets').glob(key+'.*')).as_posix()]
 for v in ['old','new']:
  f=Path('results')/v/(key+'.png')
  b=cv.imread(str(f),-1)
  a=b[:,:,3]
  h,w=a.shape
  n,l,s,c=cv.connectedComponentsWithStats((a<128).astype('uint8'))
  holes=sorted([int(k) for x,y,ww,hh,k in s[1:] if min(x,y)>0 and x+ww<w and y+hh<h],reverse=True)
  print(key,v,w,h,'holes',holes[:5],'coverage',round(float((a>128).mean()),3))
  row.append([w,h,holes[:6]])
 rows.append(row)
Path('index.html').write_text(Path('compare.tpl').read_text(encoding='utf-8-sig').replace('ROWS',json.dumps(rows,ensure_ascii=False)),encoding='utf8')
