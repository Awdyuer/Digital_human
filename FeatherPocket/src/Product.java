package cn.feather.pocket;

import android.graphics.*;
import android.content.Context;
import android.net.Uri;
import java.io.IOException;

final class Product {
    static final String[] NAMES={"挥手开场","左托展示","强调卖点","双掌托底","点赞推荐","下方引导","自动组合"};
    final Bitmap photo,frame=Bitmap.createBitmap(720,1260,Bitmap.Config.ARGB_8888);
    final Canvas c=new Canvas(frame);
    final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
    final String name;
    final int motion;
    static Bitmap load(Context ctx,Uri uri)throws IOException{
        return ImageDecoder.decodeBitmap(ImageDecoder.createSource(ctx.getContentResolver(),uri),
            (d,info,src)->{
                d.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                int w=info.getSize().getWidth(),h=info.getSize().getHeight();
                float scale=Math.min(1f,2048f/Math.max(w,h));
                d.setTargetSize(Math.max(1,Math.round(w*scale)),Math.max(1,Math.round(h*scale)));
            });
    }
    int[] actions;
    int phase;
    final Captions captions;
    final float contact;
    static float baseCenter(Bitmap b){
        long count=0,xsum=0;
        for(int y=b.getHeight()*92/100;y<b.getHeight();y+=2)
            for(int x=0;x<b.getWidth();x+=2)if((b.getPixel(x,y)>>>24)>165){count++;xsum+=x;}
        return count==0?0:(.5f*b.getWidth()-xsum/(float)count)/Math.max(b.getWidth(),b.getHeight());
    }
    final short[][] track=new short[4][500];
    Product(Context ctx,Bitmap b,String name,int motion,String script)throws IOException{
        captions=new Captions(script);c.scale(5f/3,5f/3);photo=b;analyzeShape();contact=baseCenter(b);this.name=name;this.motion=motion;
        paint.setTypeface(Typeface.DEFAULT_BOLD);
        for(int a:new int[]{1,3})try(java.io.DataInputStream in=new java.io.DataInputStream(
                new java.io.BufferedInputStream(ctx.getAssets().open("track"+a+".bin")))){
            for(int i=0;i<500;i++)track[a][i]=in.readShort();
        }
    }
    void plan(int total,short[] pcm){
        captions.align(pcm,total);
        actions=new int[total];
        // Action 6 is a product-only shot. Audio runs continuously through cuts.
        // Keep a five-frame guard before off-axis landmarks in the packed
        // left-hand and thumbs-up clips. A cut restarts the next take at zero.
        if(motion<6){
            int safe=safeFrames(motion),pos=0;
            while(pos<total){
                int remaining=total-pos;
                int show=Math.min(safe,remaining);
                if(remaining>=Math.min(90,safe+1)&&remaining<=safe+40)show=Math.min(safe,remaining-Math.min(40,remaining/4));
                if(remaining>show&&remaining-show<15)show=Math.max(1,remaining-15);
                java.util.Arrays.fill(actions,pos,pos+show,motion);pos+=show;
                int detail=Math.min(40,total-pos);
                if(total-pos-detail<24)detail=total-pos;
                java.util.Arrays.fill(actions,pos,pos+detail,6);pos+=detail;
            }
            return;
        }
        int[] order=total<75?new int[]{3,6}:total<160?new int[]{1,6,4}:
            total<255?new int[]{0,1,6,4}:total<480?new int[]{0,1,6,3,4}:new int[]{0,1,2,6,3,4,5};
        int[] weights={16,30,19,23,15,20,24};
        int sum=0;for(int a:order)sum+=weights[a];
        int prev=0,acc=0,carry=0;
        for(int a:order){
            int before=total*acc/sum;
            acc+=weights[a];
            int desired=total*acc/sum-before;
            // Move excess presenter time to the next safe talking pose,
            // keeping the duration of the product close-up unchanged.
            if(a!=6){desired+=carry;carry=0;}
            int take=Math.min(desired,safeFrames(a));
            carry+=desired-take;
            java.util.Arrays.fill(actions,prev,prev+take,a);prev+=take;
        }
        if(prev<total)java.util.Arrays.fill(actions,prev,total,6);
    }
    static int safeFrames(int action){
        return action==1?72:action==4?125:action==6?Integer.MAX_VALUE:217;
    }
    void place(float x,float bottom,float size,float alpha){
        float scale=size/Math.max(photo.getWidth(),photo.getHeight());
        float w=scale*photo.getWidth(),h=scale*photo.getHeight();
        x=Math.max(5+w/2,Math.min(427-w/2,x));
        paint.setColor(Color.WHITE);paint.setAlpha(Math.round(255*alpha));
        c.drawBitmap(photo,null,new RectF(x-w/2,bottom-h,x+w/2,bottom),paint);
        paint.setAlpha(255);
    }
    void title(float y,int color){
        if(name.isEmpty())return;
        paint.setTextAlign(Paint.Align.CENTER);paint.setTextSize(30);
        paint.setTextSize(Math.min(30,340*30/Math.max(1,paint.measureText(name))));
        paint.setColor(color);c.drawText(name,216,y,paint);
    }
    float rotation,focusX=.5f,focusY=.5f;
    // Principal axis of the cut-out and the most detailed opaque region.
    void analyzeShape(){
        int w=photo.getWidth(),h=photo.getHeight();
        double sx=0,sy=0,xx=0,xy=0,yy=0,n=0;
        double[] sharp=new double[36];double dark=0,dx=0,dy=0,bright=0;
        for(int y=2;y<h;y+=3)for(int x=2;x<w;x+=3){
            int v=photo.getPixel(x,y);
            if((v>>>24)<200)continue;
            if(Color.green(v)>190)bright++;
            if(Color.green(v)<95){dark++;dx+=x;dy+=y;}
            sx+=x;sy+=y;xx+=x*x;xy+=x*y;yy+=y*y;n++;
            int u=photo.getPixel(x-2,y),t=photo.getPixel(x,y-2);
            if((u>>>24)>200&&(t>>>24)>200){
                sharp[(6*y/h)*6+6*x/w]+=Math.abs(Color.green(v)-Color.green(u))+Math.abs(Color.green(v)-Color.green(t));
            }
        }
        if(n<10)return;
        xx-=sx*sx/n;xy-=sx*sy/n;yy-=sy*sy/n;
        if(Math.hypot(xx-yy,2*xy)>.73*(xx+yy))
            rotation=(float)(-.5*Math.toDegrees(Math.atan2(2*xy,xx-yy)));
        int k=0;for(int i=1;i<36;i++)if(sharp[i]>sharp[k])k=i;
        if(bright>n*.7 && dark>n*.001 && dark<n*.09){
            focusX=(float)(dx/dark/w);focusY=(float)(dy/dark/h);return;
        }
        if(sharp[k]>0){focusX=(k%6+.5f)/6;focusY=(k/6+.5f)/6;}
    }
    Bitmap horizontal;
    void hands(int a,float x,float y,float alpha){
        boolean both=a==3;
        if(horizontal==null){
            if(Math.abs(rotation)>4){
                Matrix m=new Matrix();m.setRotate(rotation);
                Bitmap b=Bitmap.createBitmap(photo,0,0,photo.getWidth(),photo.getHeight(),m,true);
                int l=b.getWidth(),r=0,t=b.getHeight(),bottom=0;
                for(int j=0;j<b.getHeight();j+=3)for(int i=0;i<b.getWidth();i+=3)if((b.getPixel(i,j)>>>24)>95){
                    l=Math.min(l,i);r=Math.max(r,i);t=Math.min(t,j);bottom=Math.max(bottom,j);
                }
                horizontal=r>l&&bottom>t?Bitmap.createBitmap(b,l,t,r-l+1,bottom-t+1):photo;
            }else horizontal=photo;
        }
        Bitmap b=both?horizontal:photo;
        float scale=both?Math.min(157f/b.getWidth(),Math.max(80,y-155)/b.getHeight()):116f/Math.max(b.getWidth(),b.getHeight());
        float w=b.getWidth()*scale,h=b.getHeight()*scale;
        float cx=both?x:x+contact*116;
        cx=Math.min(427-w/2,Math.max(w/2+4,cx));
        float bottom=y+7;
        int hands=both?2:1;
        for(int i=0;i<hands;i++){
            float mid=both?x+(i==0?-41:41):x;
            if(Math.abs(mid-cx)>w/2+4)continue;
            paint.setMaskFilter(new BlurMaskFilter(3,BlurMaskFilter.Blur.NORMAL));
            paint.setColor(Color.argb((int)(95*alpha),50,25,18));c.drawOval(mid-19,y+2,mid+19,y+11,paint);
            paint.setMaskFilter(null);
        }
        paint.setColor(Color.WHITE);paint.setAlpha((int)(255*alpha));
        c.drawBitmap(b,null,new RectF(cx-w/2,bottom-h,cx+w/2,bottom),paint);
        paint.setAlpha(255);
    }
    // Preserve a narrow lip of the real palms in front of the object.
    void foreground(int[] pixels,int a,float x,float y){
        float s=5f/3;
        int top=(int)((y+2)*s),end=Math.min(1260,(int)((y+8)*s));
        for(int j=top;j<end;j++)for(int i=Math.max(0,(int)((x-74)*s));i<Math.min(720,(x+74)*s);i++){
            float dx=i/s-x;
            if(a==3)dx=Math.abs(dx)-41;
            if(Math.abs(dx)>23 || j/s-y<4+dx*dx/300)continue;
            int rgb=pixels[j*720+i];
            if(Color.red(rgb)-Color.green(rgb)>20 && Color.red(rgb)>140)frame.setPixel(i,j,rgb);
        }
    }
    void detail(int index){
        int l=index,r=index;
        while(l>0&&actions[l-1]==6)l--;
        while(r+1<actions.length&&actions[r+1]==6)r++;
        float t=(index-l)/(float)Math.max(1,r-l);
        float z=Math.max(0,Math.min(1,(t-.13f)/.64f));z=z*z*(3-2*z);
        c.drawColor(0xffe6f4ed);
        paint.setColor(0xfffbfdf9);c.drawRoundRect(16,129,416,529,31,31,paint);
        title(94,0xff153f38);
        float side=350*(1+z*1.35f),scale=side/Math.max(photo.getWidth(),photo.getHeight());
        float w=scale*photo.getWidth(),h=scale*photo.getHeight();
        float x=216-w/2-z*Math.min(Math.max(0,w/2-187),Math.max(-Math.max(0,w/2-187),w*(focusX-.5f)));
        float y=329-h/2-z*Math.min(Math.max(0,h/2-187),Math.max(-Math.max(0,h/2-187),h*(focusY-.5f)));
        c.save();c.clipRect(22,136,410,522);
        paint.setColor(Color.WHITE);c.drawBitmap(photo,null,new RectF(x,y,x+w,y+h),paint);c.restore();
        paint.setTextSize(17);paint.setTextAlign(Paint.Align.CENTER);paint.setColor(0xff216554);
        c.drawText(z<.1f?"整体展示":String.format(java.util.Locale.US,"细节放大  %.1f×",1+z*1.35f),216,566,paint);
    }
    int[] draw(int[] pixels,int index,int total){
        int a=actions[index];
        if(a==6)detail(index);
        else{
            frame.setPixels(pixels,0,720,0,0,720,1260);
            if(a==1||a==3){
                float t=Math.min(1,Math.max(0,(phase-(a==1?19:5))/8f));
                if(a==3)t*=Math.min(1,Math.max(0,(224-phase)/9f));
                float x=track[a][phase*2],y=track[a][phase*2+1];
                if(t>0){hands(a,x,y,t);foreground(pixels,a,x,y);}
            }else place(a==5?349:355,a==5?472:322,135,1);
            if(!name.isEmpty()){
                paint.setTextSize(16);paint.setTextSize(Math.min(16,16*138/Math.max(1,paint.measureText(name))));paint.setTextAlign(Paint.Align.LEFT);
                float width=paint.measureText(name);
                paint.setColor(0xe0163e38);c.drawRoundRect(16,18,width+44,52,17,17,paint);
                paint.setColor(Color.WHITE);c.drawText(name,30,41,paint);
            }
        }
        captions.draw(c,index);
        frame.getPixels(pixels,0,720,0,0,720,1260);
        return pixels;
    }
}
