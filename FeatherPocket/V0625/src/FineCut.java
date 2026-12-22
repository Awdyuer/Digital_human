package cn.feather.pocket;

import android.content.Context;
import android.graphics.*;
import android.net.Uri;


/** Refine only the chosen object. Never replace inpainted pixels with the source overlay. */
final class FineCut {
    static int delta(int a,int b){
        return Math.max(Math.abs(Color.red(a)-Color.red(b)),Math.max(Math.abs(Color.green(a)-Color.green(b)),Math.abs(Color.blue(a)-Color.blue(b))));
    }
    // Recover the offset of a cropped group when a second segmentation replaced an instance.
    static Point locate(Bitmap scene,Bitmap mask){
        int w=mask.getWidth(),h=mask.getHeight(),W=scene.getWidth(),H=scene.getHeight();
        if(w>W||h>H)return null;
        int[] pos=new int[121],rgb=new int[121];int n=0;
        for(int j=1;j<=11;j++)for(int i=1;i<=11;i++){
            int x=w*i/12,y=h*j/12,c=mask.getPixel(x,y);
            if((c>>>24)>245){pos[n]=y*W+x;rgb[n++]=c;}
        }
        if(n<5||W*(long)H>2500000)return null;
        int[] src=new int[W*H];scene.getPixels(src,0,W,0,0,W,H);
        int best=n*6;Point hit=null;
        for(int y=0;y<=H-h;y++)for(int x=0;x<=W-w;x++){
            int score=0;
            for(int k=0;k<n&&score<best;k++)score+=Math.min(45,delta(src[y*W+x+pos[k]],rgb[k]));
            if(score<best){best=score;hit=new Point(x,y);if(score==0)return hit;}
        }
        return hit;
    }
    static int clamp(int a){return Math.min(255,Math.max(0,a));}
    static int paint(int rgb,int a){return (rgb&0xffffff)|(clamp(a)<<24);}
    static boolean panel(int c){
        int b=Color.blue(c),g=Color.green(c),r=Color.red(c);
        return b>g+12&&b>r+14&&b<195&&g<137&&r<128;
    }
    // Follow the visible blue cells past an OCR crop. Stop at a colour break or the photo edge.
    static boolean extend(int[] rgb,int[] matte,int w,int h,Rect box){
        int x0=box.right-1,limit=Math.min(h,box.top+box.height()*36/100);
        int support=0,first=h,last=0;
        for(int y=box.top;y<limit;y++){
            int k=y*w+x0;
            if(panel(rgb[k])&&(matte[k]>>>24)>100){support++;first=Math.min(first,y);last=y;}
        }
        if(support<box.height()*.10)return false;
        int right=x0,miss=0;
        for(int x=x0+1;x<w;x++){
            int hits=0;
            for(int y=first;y<=last;y++)if(panel(rgb[y*w+x]))hits++;
            if(hits>support*.42){right=x;miss=0;}else if(++miss>5)break;
        }
        if(right<=x0+2)return false;
        // Only extend the common band. A presenter or second lamp can occlude
        // the rest of the panel; never grow isolated columns into that area.
        int lower=Math.min(h-1,last+box.height()/20);
        for(int x=Math.max(box.left,x0-box.width()/10);x<=right;x++){
            int t=first,b=lower;
            while(t<b&&!panel(rgb[t*w+x]))t++;
            while(b>t&&!panel(rgb[b*w+x]))b--;
            if(b-t<support/3&&x<x0)continue;
            if(b-t<support/3){t=first;b=lower;}
            if(lower-b<6)b=lower;
            for(int y=t;y<=b;y++){
                int k=y*w+x;
                if(x>=x0||panel(rgb[k])||Color.blue(rgb[k])>=Color.red(rgb[k]))matte[k]=rgb[k];
            }
        }
        return true;
    }
    // Exterior background, true openings, and small foreground holes are distinct.
    static int components(int[] mask,int[] raw,int w,int h,boolean solid,boolean white,int bg,boolean feet,int threshold)throws InterruptedException{
        int[] queue=new int[mask.length];byte[] seen=new byte[mask.length];int filled=0;
        int[] step={-1,1,-w,w};

        for(int i=0;i<mask.length;i++){
            if(i%65536==0)Render.check();
            if(seen[i]!=0)continue;
            boolean hole=(mask[i]>>>24)<threshold;
            int n=1;queue[0]=i;seen[i]=1;
            boolean outside=false;
            int different=0,opaque=0;
            for(int j=0;j<n;j++){
                int k=queue[j],x=k%w;
                if(k<w||k>=mask.length-w||x==0||x==w-1)outside=true;
                if((mask[k]>>>24)>192)opaque++;
                if((raw[k]>>>24)>230&&delta(raw[k],bg)>(white?17:40))different++;
                for(int d:step){
                    int v=k+d;
                    if(v<0||v>=mask.length||d==1&&x==w-1||d==-1&&x==0||seen[v]!=0||((mask[v]>>>24)<threshold)!=hole)continue;
                    seen[v]=1;queue[n++]=v;
                }
            }
            if(hole){
                if(outside||feet||!solid||n>mask.length*.036||different<n*.72&&!(n<mask.length*.012&&!white))continue;
                for(int j=0;j<n;j++){int k=queue[j];mask[k]=raw[k];}
                filled+=n;
            }else if(threshold<=135&&n<=Math.min(50,mask.length/7000)&&(!feet||opaque<2)){
                for(int j=0;j<n;j++)mask[queue[j]]=0;
            }
        }
        return filled;
    }
    // Find connected colour beyond a detector box on a white studio background.
    // Grey cast shadows have low chroma and cannot seed a new component.
    static void recoverEnds(int[] a,int[] rgb,int w,int h,Rect box){
        int[] q=new int[a.length];int n=0;
        int[] step={1,-1,w,-w};
        for(int i=0;i<a.length;i++){
            if((a[i]>>>24)>200&&Focus.high(rgb[i])-Focus.low(rgb[i])>16)q[n++]=i;
        }
        // White bristles may have no chroma. Only use neutral evidence near
        // an upper boundary already crossed by the foreground, away from the shadow.
        int top=box.top,limit=top+Math.min(30,box.height()/12);
        for(int x=1;x<w-1;x++){
            boolean anchor=false;
            for(int y=top;y<limit;y++)if((a[y*w+x]>>>24)>150){anchor=true;break;}
            if(!anchor)continue;
            int gap=0;
            for(int y=top-1;y>=0;y--){
                int k=y*w+x;
                if(Focus.low(rgb[k])>=251){if(++gap>4)break;continue;}
                gap=0;
                if((a[k]>>>24)<201)a[k]=paint(rgb[k],clamp((253-Focus.low(rgb[k]))*26));
            }
        }
        for(int j=0;j<n;j++){
            int k=q[j];
            if(k<w||k>=a.length-w||k%w==0||k%w==w-1)continue;
            for(int d:step){
                int v=k+d,c=rgb[v];
                if((a[v]>>>24)>200||(c>>>24)<235)continue;
                if(Focus.high(c)-Focus.low(c)<10||Focus.low(c)>238)continue;
                a[v]=c;q[n++]=v;
            }
        }
    }
    static Bitmap run(Context ctx,Uri uri,Bitmap page,Rect area,Bitmap scene,Bitmap mask,Shop shop,String label)throws Exception{
        if(mask==scene||mask.getWidth()<24||mask.getHeight()<24||mask.getWidth()*(long)mask.getHeight()>2100000)return mask;
        Repair repair=shop.overlays;
        Point off=locate(scene,mask);
        if(off==null)return mask;
        boolean feet=Instances.chair(label),lamp=label.contains("太阳能"),shoe=label.contains("鞋");
        int bg=Shop.border(scene);
        boolean white=Focus.low(bg)>235,brush=label.contains("牙刷")||shop.toothbrush;
        int l=area.left+off.x,t=area.top+off.y,r=l+mask.getWidth(),b=t+mask.getHeight();
        int pad=brush&&white?Math.min(128,Math.max(mask.getWidth(),mask.getHeight())/9):8;
        Rect range=new Rect(Math.max(0,l-pad),Math.max(0,t-pad),Math.min(page.getWidth(),r+(lamp?mask.getWidth()/3:pad)),Math.min(page.getHeight(),b+pad));
        Rect box=new Rect(l-range.left,t-range.top,r-range.left,b-range.top);
        Bitmap region=null;
        if(uri!=null){
            try{
                region=ImageDecoder.decodeBitmap(ImageDecoder.createSource(ctx.getContentResolver(),uri),(decoder,info,src)->{
                    float sx=info.getSize().getWidth()/(float)page.getWidth(),sy=info.getSize().getHeight()/(float)page.getHeight();
                    if(sx>2||sy>2||range.width()*sx*range.height()*sy>2300000)throw new IllegalArgumentException();
                    decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                    decoder.setCrop(new Rect(Math.round(range.left*sx),Math.round(range.top*sy),Math.round(range.right*sx),Math.round(range.bottom*sy)));
                });
            }catch(java.io.IOException|RuntimeException ignored){}
        }
        if(region==null)region=Bitmap.createBitmap(page,range.left,range.top,range.width(),range.height());
        int w=region.getWidth(),h=region.getHeight();
        float sx=w/(float)range.width(),sy=h/(float)range.height();
        box.set(Math.round(box.left*sx),Math.round(box.top*sy),Math.round(box.right*sx),Math.round(box.bottom*sy));
        int[] rgb=new int[w*h],a=new int[w*h];
        region.getPixels(rgb,0,w,0,0,w,h);
        Bitmap layer=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(layer);Paint filter=new Paint(Paint.FILTER_BITMAP_FLAG);
        canvas.drawBitmap(mask,null,box,filter);layer.getPixels(a,0,w,0,0,w,h);
        if(lamp&&extend(rgb,a,w,h,box))shop.note+=" · 已延伸可见面板";
        if(brush&&white)recoverEnds(a,rgb,w,h,box);
        boolean kit=label.matches("(?i).*(耳机|airpods|earbud).*");
        boolean solid=shoe||brush||kit||label.matches(".*(手机|箱包|水壶).*");
        int filled=components(a,rgb,w,h,solid,white,bg,feet,solid?128:110);
        if(kit)filled+=components(a,rgb,w,h,true,white,bg,false,235);
        if(filled>0)shop.note+=" · 已补回内部像素";
        int[] fixed=null;
        if(repair.fixed!=null){
            layer.eraseColor(0);canvas.drawBitmap(repair.fixed,null,box,filter);
            fixed=new int[a.length];layer.getPixels(fixed,0,w,0,0,w,h);
        }
        int left=w,top=h,right=-1,bottom=-1;
        int[] out=new int[a.length];
        for(int y=0;y<h;y++){
            if(y%64==0)Render.check();
            for(int x=0;x<w;x++){
                int k=y*w+x,v=a[k]>>>24,c=rgb[k];
                boolean inner=x>=2&&y>=2&&x<w-2&&y<h-2;
                if(v==0&&!(brush&&white))continue;
                int peak=v,floor=v;
                if(inner){
                    for(int j=-2;j<=2;j+=2)for(int i=-2;i<=2;i+=2){
                        int q=a[k+j*w+i]>>>24;peak=Math.max(peak,q);floor=Math.min(floor,q);
                    }
                }
                if(peak<125&&v<125)continue;
                if(shoe&&v<62&&floor<30)continue;
                if(feet&&floor<110&&v>0&&shop.darkSupports){
                    int lum=Contours.lum(c);
                    if(lum>195)continue;
                    if(lum>90){
                        v=Math.min(v,clamp((205-lum)*2));
                        c=Color.rgb(Color.red(c)/2,Color.green(c)/2,Color.blue(c)/2);
                    }
                }
                if(white&&brush&&(floor<230||v<240)){
                    int chroma=Focus.high(c)-Focus.low(c);
                    int evidence=clamp(Math.max((chroma-4)*10,(242-Focus.low(c))*5));
                    if(peak>128)v=Math.max(v,evidence);
                    if(chroma<5&&Focus.low(c)>245&&floor<65&&y>box.top+12)v=Math.min(v,clamp((255-Focus.low(c))*17));
                }else if(shoe&&v<210&&Focus.low(c)>208&&floor<60)v=v/4;
                else if(feet&&white&&floor<110&&Focus.high(c)<120&&v>50)v=Math.max(v,225);
                if(v<=12)continue;
                if(v>245)v=255;
                if(white&&v<245&&v>35&&Focus.low(c)<225){
                    // Remove white matte from mixed edge colours, with a conservative gain cap.
                    float f=Math.min(.44f,(255-v)/(float)v);
                    c=Color.rgb(clamp((int)(Color.red(c)-(255-Color.red(c))*f)),clamp((int)(Color.green(c)-(255-Color.green(c))*f)),clamp((int)(Color.blue(c)-(255-Color.blue(c))*f)));
                }
                out[k]=paint(c,Math.min(v,c>>>24));
                if(fixed!=null)fixed[k]=(fixed[k]>>>24)>32&&delta(fixed[k],a[k])>2?paint(fixed[k],v):out[k];
                left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y);
            }
        }
        if(right-left<box.width()*.65||bottom-top<box.height()*.65)return mask;
        left=Math.max(0,left-1);top=Math.max(0,top-1);
        int ww=Math.min(w,right+2)-left,hh=Math.min(h,bottom+2)-top;
        Bitmap finalCut=Bitmap.createBitmap(out,top*w+left,w,ww,hh,Bitmap.Config.ARGB_8888);
        if(fixed!=null)repair.fixed=Bitmap.createBitmap(fixed,top*w+left,w,ww,hh,Bitmap.Config.ARGB_8888);
        shop.note+=" · 精细修边";
        return finalCut;
    }
}
