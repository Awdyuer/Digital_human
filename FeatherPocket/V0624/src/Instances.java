package cn.feather.pocket;

import android.content.Context;
import android.graphics.*;
import ai.onnxruntime.*;
import java.io.*;
import java.nio.*;
import java.nio.channels.FileChannel;
import java.util.*;

// YOLO11n-seg and FastSAM-s both return xywh, class scores and 32 prototype coefficients.
final class Instances {
    static final int D=640,N=8400,P=160;
    final int w,h;
    final float scale,dx,dy;
    final FloatBuffer input;
    final int[] pixels; final Bitmap image;
    static final class Box {
        RectF bounds;
        int type,index;
        float confidence,rank;
        float[] mask;
        float area(){return bounds.width()*bounds.height();}
        float overlap(Box b){
            RectF r=new RectF(bounds);
            if(!r.intersect(b.bounds))return 0;
            float common=r.width()*r.height();
            return common/(area()+b.area()-common);
        }
    }
    Instances(Bitmap image){
        this.image=image;w=image.getWidth();h=image.getHeight();
        scale=D/(float)Math.max(w,h);dx=(D-w*scale)/2;dy=(D-h*scale)/2;
        pixels=new int[w*h];image.getPixels(pixels,0,w,0,0,w,h);
        Bitmap b=Bitmap.createBitmap(D,D,Bitmap.Config.ARGB_8888);
        Canvas c=new Canvas(b);c.drawColor(0xff727272);
        c.drawBitmap(image,null,new RectF(dx,dy,D-dx,D-dy),new Paint(Paint.FILTER_BITMAP_FLAG));
        int n=D*D;int[] rgb=new int[n];b.getPixels(rgb,0,D,0,0,D,D);b.recycle();
        input=ByteBuffer.allocateDirect(12*n).order(ByteOrder.nativeOrder()).asFloatBuffer();
        for(int shift=16;shift>=0;shift-=8)for(int v:rgb)input.put(((v>>shift)&255)/255f);
        input.rewind();
    }
    List<Box> detect(Context ctx,boolean fast)throws Exception{
        String path=fast?"fastsam-s.onnx":"yolo11n-seg.onnx";
        OrtEnvironment env=OrtEnvironment.getEnvironment();
        try(OrtSession.SessionOptions opt=new OrtSession.SessionOptions()){
            opt.setIntraOpNumThreads(3);opt.setCPUArenaAllocator(false);opt.setMemoryPatternOptimization(false);
            try(android.content.res.AssetFileDescriptor fd=ctx.getAssets().openFd(path);
                FileChannel ch=new FileInputStream(fd.getFileDescriptor()).getChannel();
                OrtSession model=env.createSession(ch.map(FileChannel.MapMode.READ_ONLY,fd.getStartOffset(),fd.getLength()),opt);
                OnnxTensor tensor=OnnxTensor.createTensor(env,input.duplicate(),new long[]{1,3,D,D});
                OrtSession.Result result=model.run(Collections.singletonMap(fast?"images":"input",tensor))){
                Render.check();
                FloatBuffer det=((OnnxTensor)result.get(0)).getFloatBuffer();
                FloatBuffer proto=((OnnxTensor)result.get(1)).getFloatBuffer();
                int classes=fast?1:80;
                if(det.limit()!=(classes+36)*N||proto.limit()!=32*P*P)throw new IOException("模型输出尺寸不符");
                List<Box> candidates=new ArrayList<>(),kept=new ArrayList<>();
                for(int i=0;i<N;i++){
                    int label=0;float score=det.get(4*N+i);
                    for(int j=1;j<classes;j++){
                        float v=det.get((4+j)*N+i);
                        if(v>score){score=v;label=j;}
                    }
                    if(score<(fast?.29f:.18f)||(!fast&&label==0))continue;
                    float x=(det.get(i)-dx)/scale,y=(det.get(N+i)-dy)/scale;
                    float a=det.get(2*N+i)/(2*scale),b=det.get(3*N+i)/(2*scale);
                    Box box=new Box();box.bounds=new RectF(x-a,y-b,x+a,y+b);
                    if(!box.bounds.intersect(0,0,w,h))continue;
                    float area=box.area()/(w*h);
                    if(area<.055f||area>.989f||a<w*.045||b<h*.045)continue;
                    box.type=fast?-1:label;box.confidence=score;box.index=i;
                    box.rank=score*.48f+(float)Math.sqrt(area)*.7f-
                        .18f*(Math.abs(x/w-.5f)+Math.abs(y/h-.5f));
                    if(x+a>w*.992f||x-a<w*.008f)box.rank-=.09f;
                    candidates.add(box);
                }
                candidates.sort((a,b)->Float.compare(b.rank,a.rank));
                outer:for(Box box:candidates){
                    for(Box other:kept)if(box.overlap(other)>.62)continue outer;
                    Render.check();
                    box.mask=new float[P*P];
                    for(int j=0;j<32;j++){
                        float coef=det.get((4+classes+j)*N+box.index);
                        for(int k=0;k<P*P;k++)box.mask[k]+=coef*proto.get(j*P*P+k);
                    }
                    kept.add(box);if(kept.size()==8)break;
                }
                return kept;
            }
        }
    }
    float alpha(Box b,int x,int y){
        if(x<b.bounds.left-2||x>b.bounds.right+2||y<b.bounds.top-2||y>b.bounds.bottom+2)return 0;
        float u=Math.min(P-1.001f,Math.max(0,((x+.5f)*scale+dx)/4-.5f));
        float v=Math.min(P-1.001f,Math.max(0,((y+.5f)*scale+dy)/4-.5f));
        int i=(int)v*P+(int)u;u-=(int)u;v-=(int)v;
        float[] m=b.mask;
        float logit=(1-v)*(m[i]*(1-u)+m[i+1]*u)+v*(m[i+P]*(1-u)+m[i+P+1]*u);
        return Math.min(1,Math.max(0,.54f+logit*.41f));
    }
    // Recover only narrow gaps between two matching masks from original pixels.
    void bridge(int[] out,Box upper,Box lower){
        int left=(int)Math.max(upper.bounds.left,lower.bounds.left);
        int right=(int)Math.min(upper.bounds.right,lower.bounds.right);
        int gap=Math.max(2,Math.round(h*.085f));
        for(int x=left;x<right;x++){
            int last=-1;
            for(int y=(int)upper.bounds.centerY();y<(int)lower.bounds.centerY();y++){
                int k=y*w+x;
                if((out[k]>>>24)<155)continue;
                if(last>=0&&y-last<=gap&&last<lower.bounds.top+gap&&y>upper.bounds.bottom-gap){
                    for(int j=last+1;j<y;j++)out[j*w+x]=pixels[j*w+x];
                }
                last=y;
            }
        }
    }
    static void rankClear(List<Box> boxes,Repair overlays){
        for(Box b:boxes)b.rank-=overlays.penalty(b.bounds);
        boxes.sort((a,b)->Float.compare(b.rank,a.rank));
    }
    static boolean chair(String name){return name.matches("折叠椅|椅套|办公椅");}
    Bitmap extract(Context ctx,Shop page,String name)throws Exception{
        boolean hero=page.screen&&name.matches(".*鞋|鞋子|.*魔方|蒸锅|电热水壶");
        List<Box> list=hero?new ArrayList<>():detect(ctx,false);rankClear(list,page.overlays);
        Render.check();
        Box best=null,part=null;
        for(Box b:list){
            if(chair(name)&&b.type!=56)continue;
            if((b.confidence>=.48&&b.area()>=w*h*.11)||chair(name)&&b.confidence>=.21){best=b;break;}
        }
        boolean fast=best==null;
        if(fast){
            list=detect(ctx,true);rankClear(list,page.overlays);
            if(list.isEmpty())return null;
            best=list.get(0);
            if(hero){
                float max=-100;
                for(Box b:list){
                    int hit=0,all=0,edge=0;
                    for(int y=0;y<h;y+=6)for(int x=0;x<w;x+=6){
                        if(!b.bounds.contains(x,y))continue;
                        all++;if(alpha(b,x,y)<.5f)continue;
                        hit++;if(x<w*.02||x>w*.98||y<h*.025||y>h*.98)edge++;
                    }
                    float density=(float)hit/Math.max(1,all);
                    if(density<.24||b.area()<w*h*.075)continue;
                    float rank=b.confidence+.36f*density+.48f*(float)Math.sqrt(b.area()/(w*h))
                        -3f*edge/Math.max(1,hit)-page.overlays.penalty(b.bounds);
                    if(name.matches("蒸锅|电热水壶"))rank-=1.3f*Math.abs(.5f-b.bounds.centerX()/w)+Math.max(0,.65f-b.bounds.height()/h);
                    if(name.matches(".*鞋|鞋子")){
                        rank+=.62f*b.bounds.centerY()/h;
                        if(b.bounds.top<h*.08||b.bounds.bottom>h*.98)rank-=.3f;
                    }
                    if(rank>max){max=rank;best=b;}
                }
            }
            // A prominent logo or inset often scores above the enclosing housing.
            Box inner=best;
            for(Box outer:list){
                RectF rect=new RectF(outer.bounds);
                if(hero||outer.confidence<.40||outer.area()<1.18*inner.area()||outer.area()>2.7*inner.area()||
                    !rect.intersect(inner.bounds)||rect.width()*rect.height()<inner.area()*.90||
                    outer.bounds.width()>inner.bounds.width()*1.75||outer.bounds.height()>inner.bounds.height()*1.85)continue;
                best=outer;break;
            }
            if(best.confidence<(hero?.30:.38)||best.area()<w*h*.095)return null;
            // Combine a lamp with the panel directly above it, not the neighbouring SKU.
            if(name.equals("太阳能灯")){
                for(Box b:list){
                    if(b==best||b.bounds.centerY()>=best.bounds.top||b.area()<best.area()*.24)continue;
                    float cross=Math.min(b.bounds.right,best.bounds.right)-Math.max(b.bounds.left,best.bounds.left);
                    if(cross>best.bounds.width()*.5&&b.bounds.width()<best.bounds.width()*1.3&&
                        b.bounds.bottom>best.bounds.top-h*.09){part=b;break;}
                }
            }
        }
        boolean twin=false;
        if(!fast)for(Box b:list){
            if(b==best||b.type!=best.type||best.overlap(b)>.22||b.area()<best.area()*.63)continue;
            if(b.bounds.height()>best.bounds.height()*.8&&b.bounds.height()<best.bounds.height()*1.2){
                twin=true;
                // Prefer the complete unit, away from the edge and video overlays.
                if(page.overlays.penalty(b.bounds)<=page.overlays.penalty(best.bounds)&&b.bounds.left>w*.015&&b.bounds.right<w*.985&&b.confidence>=best.confidence*.55&&
                    (best.bounds.right>w*.985||best.bounds.left<w*.015))best=b;
            }
        }
        boolean light=false;
        if(!fast){
            int white=0,dark=0;
            for(int c:pixels){if(Focus.low(c)>222)white++;else if(Focus.high(c)<96)dark++;}
            light=white>pixels.length*.28&&dark>pixels.length*.12;
        }
        // For reflective housings, cross-check the fragmented instance mask against the full image.
        FloatBuffer sal=hero&&name.matches("蒸锅|电热水壶")?Vision.infer(ctx,image,true):null;
        int[] out=new int[w*h];int count=0,l=w,t=h,r=-1,bottom=-1;
        for(int y=0;y<h;y++){
            if(y%32==0)Render.check();
            for(int x=0;x<w;x++){
                int k=y*w+x,c=pixels[k];
                float a=alpha(best,x,y);
                if(part!=null){
                    float aux=alpha(part,x,y);
                    if(Color.red(c)>160&&Color.blue(c)<80&&y<part.bounds.centerY())aux=0;
                    if(x>best.bounds.right&&y>part.bounds.bottom-h*.07&&Focus.high(c)<110&&Color.blue(c)-Color.red(c)<20)aux=0;
                    a=Math.max(a,aux);
                    if(y>best.bounds.bottom-best.bounds.height()*.08&&Focus.low(c)>175)a=0;
                }
                if(light&&best.bounds.contains(x,y)){
                    // Preserve dark supports lost during prototype downsampling; discard white spill.
                    int lum=Focus.high(c);
                    if(lum<136&&(a>.01f||x<best.bounds.centerX()&&twin&&best.type==56))a=1;
                    if(lum>172&&twin&&best.type==56)a*=Math.max(0,(213-lum)/41f);
                }
                if(sal!=null){
                    float u=159.5f+(x+.5f-w*.5f)*300f/Math.max(w,h),v=159.5f+(y+.5f-h*.5f)*300f/Math.max(w,h);
                    int pos=(int)v*320+(int)u;u-=(int)u;v-=(int)v;
                    float m=(1-v)*((1-u)*sal.get(pos)+u*sal.get(pos+1))+v*((1-u)*sal.get(pos+320)+u*sal.get(pos+321));
                    a=Math.min(1,Math.max(0,(m-.32f)/.31f));
                }
                if(hero&&y>h*.855&&Focus.high(c)-Focus.low(c)>110&&name.matches("蒸锅|电热水壶"))a=0;
                if(a<.04f)continue;
                int val=Math.round(a*(c>>>24));
                out[k]=(c&0xffffff)|(val<<24);
                if(val>=85){count++;l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);bottom=Math.max(bottom,y);}
            }
        }
        if(part!=null)bridge(out,part,best);
        if(count<w*h*.025||count>w*h*.96||r-l<best.bounds.width()*.52||bottom-t<best.bounds.height()*.52)return null;
        if(w*h<=1800000){
            // Remove detached noise while retaining wheels and separate components.
            int[] queue=new int[out.length];boolean[] seen=new boolean[out.length];
            l=w;t=h;r=bottom=-1;
            for(int i=0;i<out.length;i++){
                if(seen[i]||(out[i]>>>24)<20)continue;
                queue[0]=i;seen[i]=true;int n=1;
                for(int j=0;j<n;j++){
                    int v=queue[j],col=v%w;
                    for(int u=v-w;u<=v+w;u+=w){
                        if(u<0||u>=out.length)continue;
                        for(int z=col>0?u-1:u;z<=(col<w-1?u+1:u);z++)
                            if(!seen[z]&&(out[z]>>>24)>=20){seen[z]=true;queue[n++]=z;}
                    }
                }
                for(int j=0;j<n;j++){
                    int v=queue[j],x=v%w,y=v/w;
                    if(n<count*(hero?.095:.008)){out[v]=0;continue;}
                    l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);bottom=Math.max(bottom,y);
                }
            }
            if(r-l<best.bounds.width()*.52||bottom-t<best.bounds.height()*.52)return null;
        }
        boolean seat=chair(name)||(!fast&&best.type==56);
        if(seat||part!=null){
            Render.check();
            Contours.refine(out,pixels,w,h,l,t,r,bottom,seat,light&&twin,part!=null);
        }
        page.overlays.left=l;page.overlays.top=t;page.overlays.mapped=true;
        page.darkSupports=seat&&light&&twin;
        page.toothbrush=!fast&&best.type==79;
        page.engine=fast?"FastSAM":"YOLO11";
        page.note="\n"+page.engine+" · "+(part!=null?"已合并相邻组件":twin?"已优选单件":"已分离主体");
        return Bitmap.createBitmap(out,t*w+l,w,r-l+1,bottom-t+1,Bitmap.Config.ARGB_8888);
    }
}
