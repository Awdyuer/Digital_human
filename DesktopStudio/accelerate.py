"""Optional Windows OpenCL 1.2 path. One command queue per rendering thread."""
import ctypes as c,threading
import numpy as np
import cv2 as cv
P,I,U,S=c.c_void_p,c.c_int,c.c_uint,c.c_size_t
local=threading.local()
SOURCE=b"""
const sampler_t sm=CLK_NORMALIZED_COORDS_FALSE|CLK_ADDRESS_CLAMP_TO_EDGE|CLK_FILTER_LINEAR;
__kernel void render(read_only image2d_t a,read_only image2d_t b,
 read_only image2d_t f,read_only image2d_t g,__global uchar4 *out,
 float z,float scale,float dx,float dy,__global const uchar4 *room,int studio){
 int x=get_global_id(0),y=get_global_id(1),i=y*get_global_size(0)+x;
 float2 p=((float2)(x,y)-(float2)(dx,dy))/scale;
 if(p.x<0||p.x>=720||p.y<0||p.y>=1260){out[i]=studio?room[i]:(uchar4)(0);return;}
 float2 uv=(p+8.5f)/(float2)(16.f,15.95f);
 float2 u=read_imagef(f,sm,uv).xy,v=read_imagef(g,sm,uv).xy;
 float4 left=read_imagef(a,sm,p+.5f-z*.25f*u);
 float4 right=read_imagef(b,sm,p+.5f-(1-z)*.25f*v);
 float4 pix=mix(left,right,z*z*(3-2*z));
 out[i]=convert_uchar4_sat_rte(studio?mix(convert_float4(room[i]),255.f*pix,pix.w):255.f*pix);
}
"""
class Projector:
    def __init__(self):
        self.dll=c.WinDLL('OpenCL.dll')
        self.objects=[]
        count=U()
        self.call('GetPlatformIDs',0,None,c.byref(count))
        platforms=(P*count.value)()
        self.call('GetPlatformIDs',count.value,platforms,None)
        device=P()
        for platform in platforms:
            if self.dll.clGetDeviceIDs(P(platform),4,1,c.byref(device),None):continue
            name=c.create_string_buffer(512)
            self.call('GetDeviceInfo',device,0x102b,S(512),name,None)
            if b'NVIDIA' in name.value:break
        else:raise RuntimeError('No NVIDIA OpenCL GPU')
        self.name=name.value.decode()
        ctx=self.create('Context',None,1,c.byref(device),None,None)
        self.q=self.create('CommandQueue',ctx,device,c.c_ulonglong(0))
        program=self.create('ProgramWithSource',ctx,1,c.byref(c.c_char_p(SOURCE)),None)
        self.call('BuildProgram',program,1,c.byref(device),None,None,None)
        self.kernel=self.create('Kernel',program,b'render')
        def image(w,h,fmt):
            return self.create('Image2D',ctx,c.c_ulonglong(4),(U*2)(0x10b5,fmt),S(w),S(h),S(0),None)
        self.images=[image(720,1260,0x10d2) for _ in range(2)]
        self.flow=[image(46,80,0x10de) for _ in range(2)]
        self.out=self.create('Buffer',ctx,c.c_ulonglong(2),S(1080*1920*4),None)
        self.refs=[None,None]
        self.bg=None
        self.room=self.create('Buffer',ctx,c.c_ulonglong(4),S(1080*1920*4),None)
    def call(self,name,*args):
        code=getattr(self.dll,'cl'+name)(*args)
        if code:raise RuntimeError((name,code))
    def create(self,name,*args):
        fn=getattr(self.dll,'clCreate'+name);fn.restype=P
        err=I();obj=P(fn(*args,c.byref(err)))
        if not obj:raise RuntimeError((name,err.value))
        self.objects.append((name.replace('ProgramWithSource','Program').replace('Image2D','MemObject').replace('Buffer','MemObject'),obj))
        return obj
    def __del__(self):
        for name,obj in reversed(getattr(self,'objects',[])):
            getattr(self.dll,'clRelease'+name)(obj)
    def upload(self,obj,b):
        self.call('EnqueueWriteImage',self.q,obj,1,(S*3)(),(S*3)(b.shape[1],len(b),1),S(0),S(0),P(b.ctypes.data),0,None,None)
    def project(self,take,t,scale,dx,dy,W,H,room=None):
        pos=min(239,24*(t+take.start));k=min(238,int(pos));z=pos-k
        b,g=take.get(k);d,h=take.get(k+1)
        if self.refs[1] is b:self.refs.reverse();self.images.reverse()
        for i,im in enumerate((b,d)):
            if self.refs[i] is not im:
                self.upload(self.images[i],im if take.room else cv.cvtColor(im,cv.COLOR_BGR2BGRA))
                self.refs[i]=im
            flow=np.zeros((80,46,4),'f');flow[:,:,:2]=take.flow[k,i]
            self.upload(self.flow[i],flow)
        if room is not None and room is not self.bg:
            backdrop=cv.cvtColor(room,cv.COLOR_BGR2BGRA)
            self.call('EnqueueWriteBuffer',self.q,self.room,1,S(0),S(backdrop.nbytes),P(backdrop.ctypes.data),0,None,None)
            self.bg=room
        for i,arg in enumerate([*self.images,*self.flow,self.out,*map(c.c_float,(z,scale,dx,dy)),self.room,I(room is not None)]):
            self.call('SetKernelArg',self.kernel,i,S(c.sizeof(arg)),c.byref(arg))
        self.call('EnqueueNDRangeKernel',self.q,self.kernel,2,None,(S*2)(W,H),None,0,None,None)
        result=np.empty((H,W,4),np.uint8)
        self.call('EnqueueReadBuffer',self.q,self.out,1,S(0),S(result.nbytes),P(result.ctypes.data),0,None,None)
        return result,np.rint(g*(1-z)+h*z).astype(int),take.lip[k]*(1-z)+take.lip[k+1]*z
def projector():
    if not hasattr(local,'gpu'):
        try:local.gpu=Projector()
        except (RuntimeError,OSError,AttributeError):local.gpu=None
    return local.gpu
