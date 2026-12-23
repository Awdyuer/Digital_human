"""Optional cloud calls. No key storage or automatic uploads."""
import base64,json,urllib.request,urllib.error
import cv2 as cv
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def request(key,model,description,image=None):
    if not key.isascii() or not key.isprintable() or len(key)<10:raise ValueError('请检查密钥格式')
    if image is None:
        url='https://api.deepseek.com/chat/completions'
        content=description
        extra={'thinking':{'type':'disabled'}}
    else:
        url='https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions'
        h,w=image.shape[:2];scale=min(1,640/max(h,w))
        im=cv.resize(image,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
        a=im[:,:,3:]/255.
        raw=cv.imencode('.jpg',(im[:,:,:3]*a+255*(1-a)).astype('uint8'),[1,83])[1]
        content=[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(raw).decode('ascii')}},{'type':'text','text':description}]
        extra={'enable_thinking':False}
    data={'model':model,'max_tokens':220,'messages':[{'role':'user','content':content}],**extra}
    req=urllib.request.Request(url,json.dumps(data).encode(),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=25) as r:
            result=json.load(r)['choices'][0]['message']['content'].strip()
            if not result:raise ValueError('未返回结果')
            return result
    except urllib.error.HTTPError as e:raise ValueError(f'云端请求未成功（{e.code}），请检查密钥、模型和余额') from None

