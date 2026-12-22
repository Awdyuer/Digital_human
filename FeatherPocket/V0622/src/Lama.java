package cn.feather.pocket;

import android.content.Context;
import android.graphics.*;
import ai.onnxruntime.*;
import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.util.*;

// Only the masked region is written back. Use the unsegmented crop as context
// when available, so that the network can see both sides of the silhouette.
final class Lama {
    static final int D=256,N=D*D;
    static int clamp(int i,int n){return Math.max(0,Math.min(n-1,i));}
    static FloatBuffer buffer(int size){
        return ByteBuffer.allocateDirect(size*4).order(ByteOrder.nativeOrder()).asFloatBuffer();
    }
    static FloatBuffer infer(Context ctx,FloatBuffer im,FloatBuffer holes)throws Exception{
        OrtEnvironment env=OrtEnvironment.getEnvironment();
        try(OrtSession.SessionOptions opt=new OrtSession.SessionOptions()){
            opt.setIntraOpNumThreads(3);
            opt.setCPUArenaAllocator(false);
            opt.setMemoryPatternOptimization(false);
            try(android.content.res.AssetFileDescriptor fd=ctx.getAssets().openFd("lama256.onnx");
                FileChannel ch=new FileInputStream(fd.getFileDescriptor()).getChannel();
                OrtSession model=env.createSession(ch.map(FileChannel.MapMode.READ_ONLY,fd.getStartOffset(),fd.getLength()),opt);
                OnnxTensor image=OnnxTensor.createTensor(env,im,new long[]{1,3,D,D});
                OnnxTensor mask=OnnxTensor.createTensor(env,holes,new long[]{1,1,D,D})){
                Map<String,OnnxTensor> inputs=new HashMap<>();
                inputs.put("image",image);inputs.put("mask",mask);
                Render.check();
                try(OrtSession.Result out=model.run(inputs)){
                    Render.check();
                    return ((OnnxTensor)out.get(0)).getFloatBuffer();
                }
            }
        }
    }
    static Bitmap restore(Context ctx, Bitmap cut,Bitmap raw,int left,int top,boolean[] mask)throws Exception{
        int w=cut.getWidth(),h=cut.getHeight(),l=w,t=h,r=-1,b=-1;
        int[] src=new int[w*h];cut.getPixels(src,0,w,0,0,w,h);
        for(int i=0;i<src.length;i++)if(mask[i]){
            int x=i%w,y=i/w;
            l=Math.min(l,x);t=Math.min(t,y);r=Math.max(r,x);b=Math.max(b,y);
        }
        if(r<l)throw new IOException("空选区");
        int side=Math.max(128,Math.round(2.3f*Math.max(r-l+1,b-t+1)));
        int x0=(l+r-side)/2,y0=(t+b-side)/2;
        float scale=side/(float)D;
        Bitmap tile=Bitmap.createBitmap(D,D,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(tile);canvas.drawColor(0xffbbbbbb);
        Paint paint=new Paint(Paint.FILTER_BITMAP_FLAG);
        canvas.scale(1/scale,1/scale);
        if(raw!=null)canvas.drawBitmap(raw,-left-x0,-top-y0,paint);
        canvas.drawBitmap(cut,-x0,-y0,paint);
        int[] pix=new int[N];tile.getPixels(pix,0,D,0,0,D,D);
        FloatBuffer im=buffer(3*N),holes=buffer(N);
        for(int i=0;i<N;i++){
            int c=pix[i];
            im.put(i,Color.red(c)/255f);im.put(i+N,Color.green(c)/255f);im.put(i+2*N,Color.blue(c)/255f);
        }
        // Forward projection with a guard band keeps thin strokes in the mask.
        for(int y=t;y<=b;y++)for(int x=l;x<=r;x++)if(mask[y*w+x]){
            int u=(int)((x-x0)/scale),v=(int)((y-y0)/scale);
            for(int j=v-1;j<=(int)((y+1-y0)/scale)+1;j++)
                for(int i=u-1;i<=(int)((x+1-x0)/scale)+1;i++)
                    if(i>=0&&j>=0&&i<D&&j<D)holes.put(j*D+i,1);
        }
        FloatBuffer result=infer(ctx,im,holes);
        for(int i=0;i<N;i++){
            float red=result.get(i),green=result.get(i+N),blue=result.get(i+2*N);
            if(!Float.isFinite(red+green+blue))throw new IOException("模型输出异常");
            pix[i]=Color.rgb(clamp(Math.round(red),256),clamp(Math.round(green),256),clamp(Math.round(blue),256));
        }
        tile.setPixels(pix,0,D,0,0,D,D);
        Bitmap expanded=Bitmap.createScaledBitmap(tile,side,side,true);
        int[] dst=src.clone();
        int gap=Math.min(96,Math.min(w,h)/5);
        for(int y=t;y<=b;y++)for(int x=l;x<=r;x++){
            int k=y*w+x;if(!mask[k])continue;
            int a=src[k]>>>24,c=expanded.getPixel(x-x0,y-y0);
            if(a<180&&bridge(src,mask,w,h,x,y,gap,c))a=255;
            if(a!=0)dst[k]=(a<<24)|(c&0xffffff);
        }
        expanded.recycle();if(expanded!=tile)tile.recycle();
        return Bitmap.createBitmap(dst,w,h,Bitmap.Config.ARGB_8888);
    }
    // Only close a gap bracketed by opaque product pixels matching the prediction.
    static boolean bridge(int[] src,boolean[] mask,int w,int h,int x,int y,int gap,int c){
        for(int axis=0;axis<2;axis++){
            int step=axis==0?1:w,pos=axis==0?x:y,n=axis==0?w:h;
            int start=y*w+x,span=0;
            for(int sign=-1;sign<=1;sign+=2){
                int i=1;
                while(i<=gap&&pos+i*sign>=0&&pos+i*sign<n&&mask[start+i*step*sign])i++;
                if(i>gap||pos+i*sign<0||pos+i*sign>=n){span=gap+1;break;}
                int p=src[start+i*step*sign];
                if((p>>>24)<200||Math.abs(Color.red(p)-Color.red(c))+Math.abs(Color.green(p)-Color.green(c))+Math.abs(Color.blue(p)-Color.blue(c))>135){span=gap+1;break;}
                span+=i;
            }
            if(span<=gap)return true;
        }
        return false;
    }
}
