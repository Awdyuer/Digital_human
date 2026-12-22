package cn.feather.pocket;

import ai.onnxruntime.*;
import android.graphics.*;
import android.content.Context;
import java.io.*;
import java.nio.*;
import java.util.*;

final class Vision {
    Bitmap cut;
    String name="",facts="";
    static FloatBuffer infer(Context ctx,Bitmap src,boolean segment)throws Exception{
        int d=segment?320:224,n=d*d;
        Bitmap b=Bitmap.createBitmap(d,d,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(b);canvas.drawColor(segment?Shop.border(src):Color.WHITE);
        RectF dst=new RectF(0,0,d,d);
        if(segment){
            float scale=(d-20f)/Math.max(src.getWidth(),src.getHeight());
            float x=(d-src.getWidth()*scale)/2,y=(d-src.getHeight()*scale)/2;
            dst.set(x,y,d-x,d-y);
        }
        canvas.drawBitmap(src,null,dst,new Paint(Paint.FILTER_BITMAP_FLAG));
        int[] px=new int[n];b.getPixels(px,0,d,0,0,d,d);b.recycle();
        float[] means=segment?new float[]{.485f,.456f,.406f}:new float[]{.48145466f,.4578275f,.40821073f};
        float[] sd=segment?new float[]{.229f,.224f,.225f}:new float[]{.26862954f,.26130258f,.27577711f};
        float[] input=new float[n*3];
        for(int i=0;i<n;i++)for(int j=0;j<3;j++)
            input[j*n+i]=(((px[i]>>(16-8*j))&255)/255f-means[j])/sd[j];
        OrtEnvironment env=OrtEnvironment.getEnvironment();
        try(OrtSession.SessionOptions opt=new OrtSession.SessionOptions()){
            opt.setIntraOpNumThreads(3);opt.setCPUArenaAllocator(false);
            String file=segment?"u2netp.onnx":"clip.onnx";
            try(android.content.res.AssetFileDescriptor fd=ctx.getAssets().openFd(file);
                java.nio.channels.FileChannel channel=new FileInputStream(fd.getFileDescriptor()).getChannel();
                OrtSession model=env.createSession(channel.map(java.nio.channels.FileChannel.MapMode.READ_ONLY,fd.getStartOffset(),fd.getLength()),opt);
                OnnxTensor x=OnnxTensor.createTensor(env,FloatBuffer.wrap(input),new long[]{1,3,d,d});
                OrtSession.Result r=model.run(Collections.singletonMap(segment?"input.1":"pixel_values",x))){
                return ((OnnxTensor)r.get(0)).getFloatBuffer();
            }
        }
    }
    static Bitmap isolate(Context ctx,Bitmap src)throws Exception{return isolate(ctx,src,null);}
    static Bitmap isolate(Context ctx,Bitmap src,Shop page)throws Exception{
        int w=src.getWidth(),h=src.getHeight();
        FloatBuffer mask=infer(ctx,src,true);
        int[] p=new int[w*h];src.getPixels(p,0,w,0,0,w,h);
        float scale=300f/Math.max(w,h);
        int left=w,top=h,right=0,bottom=0,count=0;
        for(int j=0;j<h;j++)for(int i=0;i<w;i++){
            float x=159.5f+(i+.5f-w*.5f)*scale,y=159.5f+(j+.5f-h*.5f)*scale;
            int k=(int)y*320+(int)x;float a=x-(int)x,b=y-(int)y;
            float m=(1-b)*((1-a)*mask.get(k)+a*mask.get(k+1))+b*((1-a)*mask.get(k+320)+a*mask.get(k+321));
            int pos=j*w+i;
            int alpha=Math.round((p[pos]>>>24)*Math.min(1,Math.max(0,(m-.18f)/.64f)));
            p[pos]=(p[pos]&0xffffff)|(alpha<<24);
            if(alpha>100){
                left=Math.min(i,left);top=Math.min(j,top);right=Math.max(i,right);bottom=Math.max(j,bottom);count++;
            }
        }
        if(count<w*h*.007 || count>w*h*.985)return src;
        if(w*h<=1500000)restoreHoles(src,p,w,h);
        if(page!=null&&page.screen&&page.region!=null){
            Bitmap improved=Focus.clean(src,p,w,h,page);
            if(improved!=null)return improved;
        }
        return Bitmap.createBitmap(p,top*w+left,w,right-left+1,bottom-top+1,Bitmap.Config.ARGB_8888);
    }
    // Restore small enclosed false negatives only if they differ from the surrounding backdrop.
    static void restoreHoles(Bitmap src,int[] p,int w,int h){
        int bg=Shop.border(src);
        boolean[] seen=new boolean[p.length];
        int[] q=new int[p.length];
        int[] offsets={-1,1,-w,w};
        for(int i=0;i<p.length;i++){
            if(seen[i]||(p[i]>>>24)>=160)continue;
            q[0]=i;int count=1;seen[i]=true;boolean exterior=false;
            for(int k=0;k<count;k++){
                int j=q[k];
                if(j<w||j>=p.length-w||j%w==0||j%w==w-1){exterior=true;continue;}
                for(int d:offsets)if(!seen[j+d]&&(p[j+d]>>>24)<160){
                    seen[j+d]=true;q[count++]=j+d;
                }
            }
            if(exterior||count>p.length*.035)continue;
            long delta=0;
            for(int k=0;k<count;k++)delta+=Math.abs(Color.green(p[q[k]])-Color.green(bg));
            if(delta>count*9)for(int k=0;k<count;k++)p[q[k]]=src.getPixel(q[k]%w,q[k]/w);
        }
    }
    static String classify(Context ctx,Bitmap src,boolean screenshot,Shop page)throws Exception{
        FloatBuffer vec=infer(ctx,src,false);
        double sum=0;for(int i=0;i<512;i++)sum+=vec.get(i)*vec.get(i);
        double best=-1,second=-1;String label="";
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(ctx.getAssets().open("items.bin")))){
            int n=in.readInt();
            for(int i=0;i<n;i++){
                String item=in.readUTF();
                if(item.equals("电动牙刷"))item="牙刷";
                double dot=0;for(int j=0;j<512;j++)dot+=vec.get(j)*in.readFloat();
                dot/=Math.sqrt(sum);
                if(dot>best){if(!label.equals(item))second=best;best=dot;label=item;}
                else if(!label.equals(item))second=Math.max(second,dot);
            }
        }
        if(best>=.21&&!label.equals("其他"))page.visual=label+(best-second<.008?"？":"");
        return best<(screenshot?.24:.21)||best-second<(screenshot?.018:.008)||label.equals("其他")?"":label;
    }
    static String colors(Bitmap b){
        Map<String,Integer> counts=new LinkedHashMap<>();
        float[] hsv=new float[3];int total=0;
        for(int y=0;y<b.getHeight();y+=3)for(int x=0;x<b.getWidth();x+=3){
            int p=b.getPixel(x,y);if((p>>>24)<225)continue;
            Color.colorToHSV(p,hsv);float h=hsv[0],s=hsv[1],v=hsv[2];
            String color=v<.17?"黑色":s<.12?(v>.83?"白色":"灰色"):
                h<15||h>=345?"红色":h<45?(v<.65?"棕色":"橙色"):h<70?"黄色":
                h<175?(v>.77&&s<.43?"薄荷绿":v<.62?"深绿色":h>152?"青绿色":"绿色"):
                h<200?"青色":h<255?"蓝色":h<310?"紫色":"粉色";
            counts.put(color,counts.getOrDefault(color,0)+1);total++;
        }
        List<String> keys=new ArrayList<>(counts.keySet());
        keys.sort((a,c)->counts.get(c)-counts.get(a));
        if(keys.isEmpty())return "";
        String first=keys.get(0);
        if(first.equals("薄荷绿") && counts.getOrDefault("深绿色",0)>total*.018){
            String detail=counts.getOrDefault("白色",0)>total*.035?"，再加上一点白色，整体看着很清爽":"，深浅两种绿色放在一起，看起来很清爽";
            return "第一眼看到的是大面积的薄荷绿，仔细看，还有深绿色的细节"+detail;
        }
        if(keys.size()<2||counts.get(keys.get(1))<total*.09)return "画面里最显眼的是"+first;
        return "从图上看，"+first+"和"+keys.get(1)+"搭配在一起";
    }
}
