package cn.feather.pocket;

import android.graphics.*;
import java.util.*;

// UI geometry is measured on the screenshot before cropping. Only the final
// product pixels are retouched; source, OCR input and alpha remain unchanged.
final class Repair {
    static final class Icon {
        final float x,y,r;
        final boolean play;
        Icon(float x,float y,float r,boolean play){this.x=x;this.y=y;this.r=r;this.play=play;}
    }
    final List<Icon> icons=new ArrayList<>();
    final List<RectF> windows=new ArrayList<>();
    int left,top;
    boolean mapped;
    Bitmap fixed;
    String report="";
    private static final int W=540;
    static boolean bright(int c){return Focus.low(c)>207;}
    static boolean orange(int c){return Color.red(c)>222&&Color.green(c)<112&&Color.blue(c)<72;}
    static boolean hit(int[] rgb,int x,int y){
        int k=y*W+x;
        return bright(rgb[k])||bright(rgb[k-1])||bright(rgb[k+1])||bright(rgb[k-W])||bright(rgb[k+W]);
    }
    static Repair find(Bitmap image,Rect area){
        Repair result=new Repair();
        if(image.getWidth()<240)return result;
        float unit=image.getWidth()/(float)W;
        int height=Math.min(735,Math.round(image.getHeight()/unit));
        if(height<200)return result;
        Bitmap mini=Bitmap.createBitmap(W,height,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(mini);
        canvas.drawBitmap(image,null,new RectF(0,0,W,image.getHeight()/unit),new Paint(Paint.FILTER_BITMAP_FLAG));
        int[] rgb=new int[W*height];mini.getPixels(rgb,0,W,0,0,W,height);mini.recycle();
        // A left arrow needs a shaft, two diagonals and dark gaps on both sides.
        scan:for(int y=27;y<Math.min(height-26,140);y++)for(int x=8;x<72;x++){
            if(!bright(rgb[y*W+x])||bright(rgb[y*W+x-1]))continue;
            int run=1;
            while(run<42&&bright(rgb[y*W+x+run]))run++;
            if(run<18||run>=42)continue;
            int hits=0,spaces=0;
            for(int sign:new int[]{-1,1})for(int k=3;k<=run*.39;k++){
                if(hit(rgb,x+k,y+sign*k))hits++;
                if(!bright(rgb[(y+sign*k)*W+x+run*2/3]))spaces++;
            }
            if(hits>=2*(int)(run*.39)-6&&spaces>=2*(int)(run*.39)-6){
                result.icons.add(new Icon((x+run*.5f)*unit-area.left,y*unit-area.top,run*.77f*unit,false));
                break scan;
            }
        }
        // A white triangular play glyph surrounded by a circular stroke.
        int best=0;
        Icon play=null;
        for(int cy=Math.max(91,(int)(area.top/unit));cy<Math.min(height-91,area.bottom/unit);cy++){
            for(int cx=259;cx<=281;cx++){
                if(!bright(rgb[cy*W+cx]))continue;
                for(int r=34;r<=86;r++){
                    int dx=r/5,dy=r/3;
                    if(!bright(rgb[(cy-dy)*W+cx-dx])||!bright(rgb[(cy+dy)*W+cx-dx])||
                       !bright(rgb[cy*W+cx+r/4])||bright(rgb[cy*W+cx-r/3])||
                       bright(rgb[(cy-dy)*W+cx+dx])||bright(rgb[(cy+dy)*W+cx+dx]))continue;
                    int score=0,contrast=0,exact=0;
                    for(int k=0;k<48;k++){
                        double a=k*Math.PI/24;
                        int u=cx+(int)Math.round(Math.cos(a)*r),v=cy+(int)Math.round(Math.sin(a)*r);
                        if(hit(rgb,u,v))score++;
                        if(bright(rgb[v*W+u]))exact++;
                        if(!bright(rgb[(cy+(int)(Math.sin(a)*(r-5)))*W+cx+(int)(Math.cos(a)*(r-5))]))contrast++;
                    }
                    int quality=score+contrast+exact;
                    if(score>=36&&contrast>=27&&exact>=18&&quality>best){
                        best=quality;
                        play=new Icon(cx*unit-area.left,cy*unit-area.top,r*unit,true);
                    }
                }
            }
        }
        if(play!=null)result.icons.add(play);
        // Floating video cards have a saturated footer with white text, a
        // tall portrait above it, and a frame on at least one side.
        for(int y=200;y<height-4;y++){
            for(int x=0;x<W;x++){
                if(!orange(rgb[y*W+x]))continue;
                int end=x;
                while(end<W&&orange(rgb[y*W+end]))end++;
                int width=end-x;
                if(width>=73&&width<=167&&(x<55||end>W-55||x>=W-145)){
                    int bottom=y;
                    while(bottom<height&&bottom-y<52&&orange(rgb[bottom*W+x+4]))bottom++;
                    int tall=bottom-y,white=0,frame=0;
                    if(tall>=17&&tall<50){
                        for(int j=y;j<bottom;j++)for(int i=x;i<end;i++)if(bright(rgb[j*W+i]))white++;
                        // A volume slider can hide the right end of the footer.
                        int cardEnd=x>=W-145&&end<=W-52?W-18:end;
                        int top=Math.max(0,bottom-Math.round((cardEnd-x)*1.83f));
                        for(int j=top;j<y;j++)if((x>=3&&Focus.high(rgb[j*W+x-3])<185)||
                              (end<W-3&&Focus.high(rgb[j*W+end+2])<185))frame++;
                        if(white>width*tall*.026&&frame>(y-top)*.50){
                            result.windows.add(new RectF((x-5)*unit-area.left,(top-5)*unit-area.top,
                                (cardEnd+5)*unit-area.left,(bottom+5)*unit-area.top));
                            y=bottom;break;
                        }
                    }
                }
                x=end-1;
            }
        }
        return result;
    }
    float penalty(RectF box){
        float cost=0;
        for(RectF window:windows){
            RectF overlap=new RectF(window);
            if(overlap.intersect(box))cost+=Math.min(.38f,overlap.width()*overlap.height()/(box.width()*box.height()));
        }
        for(Icon icon:icons)if(icon.play&&box.contains(icon.x,icon.y))cost+=.18f;
        return cost;
    }
    int passes;
    void enhance(android.content.Context ctx,Bitmap src,Bitmap raw)throws InterruptedException{
        if(!mapped||icons.isEmpty()&&windows.isEmpty())return;
        int w=src.getWidth(),h=src.getHeight();
        int[] pixels=new int[w*h];src.getPixels(pixels,0,w,0,0,w,h);
        int visible=0;
        for(int p:pixels)if((p>>>24)>100)visible++;
        if(visible<100)return;
        Bitmap current=src;
        String status="";
        try{
            for(int j=0;j<icons.size()+windows.size();j++){
                Render.check();
                Icon ic=j<icons.size()?icons.get(j):null;
                Rect rect=new Rect();
                float cx=0,cy=0,r=0;
                String label;
                if(ic!=null){
                    cx=ic.x-left;cy=ic.y-top;r=ic.r+Math.max(3,ic.r*.065f);
                    new RectF(cx-r,cy-r,cx+r,cy+r).roundOut(rect);
                    label=ic.play?"播放键":"返回箭头";
                }else{
                    windows.get(j-icons.size()).roundOut(rect);
                    rect.offset(-left,-top);rect.inset(-5,-5);label="浮窗";
                }
                if(!rect.intersect(0,0,w,h)){
                    if(ic==null||ic.play)status+=" · 已避开"+label;
                    continue;
                }
                boolean[] hole=new boolean[w*h];int covered=0;
                for(int y=rect.top;y<rect.bottom;y++)for(int x=rect.left;x<rect.right;x++){
                    if(ic!=null&&Math.hypot(x-cx,y-cy)>r)continue;
                    hole[y*w+x]=true;
                    if((pixels[y*w+x]>>>24)>100)covered++;
                }
                if(covered<Math.max(20,visible*.001)){status+=" · 已避开"+label;continue;}
                if(covered>visible*.30||passes>=3){status+=" · "+label+"遮挡较大，请换图";continue;}
                current=Lama.restore(ctx,current,raw,left,top,hole);
                passes++;status+=" · LaMa 修复"+label;
            }
            fixed=current==src?null:current;report=status;
        }catch(InterruptedException e){throw e;}
        catch(Exception|LinkageError|OutOfMemoryError e){
            android.util.Log.w("Pocket","LaMa fallback",e);
            passes=0;fixed=null;report=" · LaMa 不可用，基础修复";
            apply(src);
        }
    }
    void apply(Bitmap src)throws InterruptedException{
        if(!mapped||icons.isEmpty()&&windows.isEmpty())return;
        int w=src.getWidth(),h=src.getHeight();
        int[] rgb=new int[w*h];src.getPixels(rgb,0,w,0,0,w,h);
        int visible=0;
        for(int c:rgb)if((c>>>24)>100)visible++;
        if(visible<100)return;
        boolean[] mask=new boolean[rgb.length];
        int count=0;
        for(Icon icon:icons){
            float cx=icon.x-left,cy=icon.y-top,r=icon.r;
            int before=count;
            int pad=Math.max(2,Math.round(r*.055f));
            int reach=(int)r+pad+2;
            int[] orig=rgb.clone();
            boolean[] prior=mask.clone();
            for(int y=Math.max(0,(int)cy-reach);y<=Math.min(h-1,cy+reach);y++){
                for(int x=Math.max(0,(int)cx-reach);x<=Math.min(w-1,cx+reach);x++){
                    int k=y*w+x,c=orig[k];
                    if((c>>>24)<80)continue;
                    float dist=(float)Math.hypot(x-cx,y-cy);
                    if(dist>r+pad)continue;
                    boolean symbol=icon.play?dist<r*.54f||Math.abs(dist-r)<pad*1.5f:dist<r*.76f;
                    if(symbol&&Focus.low(c)>164){
                        for(int j=Math.max(0,y-pad);j<=Math.min(h-1,y+pad);j++)
                            for(int i=Math.max(0,x-pad);i<=Math.min(w-1,x+pad);i++){
                                int v=j*w+i;
                                if(!mask[v]&&(orig[v]>>>24)>64){mask[v]=true;count++;}
                            }
                    }else if(dist<r&&Focus.high(c)<177){
                        // Compensate for the translucent dark circle. Feather at its edge.
                        float gain=1+Math.min(1,(r-dist)/Math.max(2,pad))*(icon.play?.28f:.41f);
                        rgb[k]=Color.argb(c>>>24,Math.round(Color.red(c)*gain),Math.round(Color.green(c)*gain),Math.round(Color.blue(c)*gain));
                    }
                }
            }
            if(count-before<10){rgb=orig;mask=prior;count=before;report+=icon.play?" · 已避开播放键":"";}
            else report+=icon.play?" · 播放键补纹":" · 返回箭头补纹";
        }
        for(RectF window:windows){
            Rect rect=new Rect();window.roundOut(rect);rect.offset(-left,-top);
            if(!rect.intersect(0,0,w,h)){report+=" · 已避开浮窗";continue;}
            int n=0;
            for(int y=rect.top;y<rect.bottom;y++)for(int x=rect.left;x<rect.right;x++)if((rgb[y*w+x]>>>24)>100)n++;
            if(n<visible*.002){report+=" · 已避开浮窗";continue;}
            if(n>visible*.045){report+=" · 浮窗较大，建议换图";continue;}
            for(int y=rect.top;y<rect.bottom;y++)for(int x=rect.left;x<rect.right;x++){
                int k=y*w+x;
                if(!mask[k]&&(rgb[k]>>>24)>64){mask[k]=true;count++;}
            }
            report+=" · 浮窗边缘补纹";
        }
        if(count>=10&&count<=visible*.12){
            fixed=fill(rgb,mask,w,h);
            if(fixed==null)report=" · 缺少参考纹理，请换图";
        }else if(count>=10)report=" · 遮挡较大，已保留原图";
    }
    // Fill a mask from its perimeter inward. Prefer pairs of similar opposite
    // neighbours so that edges continue through the hole. Alpha never changes.
    static Bitmap fill(int[] rgb,boolean[] mask,int w,int h)throws InterruptedException{
        int[] q=new int[rgb.length];boolean[] queued=new boolean[rgb.length];
        int[] du={1,0,-1,0,1,-1,1,-1},dv={0,1,0,-1,1,-1,-1,1};
        int tail=0;
        for(int k=0;k<mask.length;k++)if(mask[k]){
            int x=k%w,y=k/w;
            for(int d=0;d<4;d++){
                int i=x+du[d],j=y+dv[d];
                if(i>=0&&i<w&&j>=0&&j<h&&!mask[j*w+i]&&(rgb[j*w+i]>>>24)>100){
                    q[tail++]=k;queued[k]=true;break;
                }
            }
        }
        if(tail==0)return null;
        for(int index=0;index<tail;index++){
            if(index%512==0)Render.check();
            int k=q[index],x=k%w,y=k/w;
            float red=0,green=0,blue=0,total=0;
            for(int d=0;d<8;d++){
                int i=x+du[d],j=y+dv[d];
                if(i<0||i>=w||j<0||j>=h)continue;
                int at=j*w+i;
                if(mask[at]){
                    if(!queued[at]){q[tail++]=at;queued[at]=true;}
                    continue;
                }
                int v=rgb[at];if((v>>>24)<65)continue;
                float weight=d<4?1:.7f;
                for(int step=1;step<=32;step++){
                    int u=x-du[d]*step,t=y-dv[d]*step;
                    if(u<0||u>=w||t<0||t>=h)break;
                    if(mask[t*w+u])continue;
                    int b=rgb[t*w+u];if((b>>>24)<65)break;
                    int delta=Math.abs(Color.red(v)-Color.red(b))+Math.abs(Color.green(v)-Color.green(b))+Math.abs(Color.blue(v)-Color.blue(b));
                    weight*=1+60f/(delta+5);
                    break;
                }
                red+=weight*Color.red(v);green+=weight*Color.green(v);blue+=weight*Color.blue(v);total+=weight;
            }
            if(total>0)rgb[k]=Color.argb(rgb[k]>>>24,Math.round(red/total),Math.round(green/total),Math.round(blue/total));
            mask[k]=false;
        }
        return Bitmap.createBitmap(rgb,w,h,Bitmap.Config.ARGB_8888);
    }
}
