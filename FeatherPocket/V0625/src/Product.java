package cn.feather.pocket;

import android.graphics.*;
import android.content.Context;
import android.net.Uri;
import java.io.IOException;

final class Product {
    // Selection 6 is the default mix. In a frame plan, 6 means a detail insert.
    static final String[] NAMES={"挥手开场","左托展示","强调卖点","双掌托底","点赞推荐","下方引导","自然讲解",
        "右站左展","左站右展","轻移迎宾","侧身回眸","挑眉开场","掌心讲解","前倾下扫","向前递掌","双手框景","舒展收尾","交替比较","低位展示",
        "左右展示","近景推荐","卖点拆解","活力开场","下单引导"};
    static final int[] MIX={6,19,20,21,22,23};
    static final int[][] TAKES={
        {9,14,12,7,18,16},{7,8,17,3,15,10},{11,14,15,12,18,16},
        {12,17,2,18,8,15},{0,11,9,14,7,4},{14,13,8,12,16,5}};
    static int mixIndex(int id){
        for(int i=0;i<MIX.length;i++)if(MIX[i]==id)return i;
        return -1;
    }
    // For short speech, cue the gesture instead of replaying its idle lead-in.
    int cue(int at){
        int a=actions[at],end=at;
        while(end<actions.length&&actions[end]==a)end++;
        int[] starts={0,0,0,0,0,0,0,14,12,0,10,12,34,20,12,112,76,21,69};
        // In a mix, enter on the steady open palm after the fast head dip (frames 72-91).
        if(a==7 && mixIndex(motion)>=0 && end-at<=156)return 94;
        return Math.max(0,Math.min(starts[a],safeFrames(a)-(end-at)));
    }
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
    float phase,visibility=1,faceX,faceY,faceWidth;
    final Studio studio;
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
        this(ctx,b,name,motion,script,true,script);
    }
    Product(Context ctx,Bitmap b,String name,int motion,String script,boolean smart,String narration)throws IOException{
        captions=new Captions(script);c.scale(5f/3,5f/3);photo=b;if(b!=null)analyzeShape();contact=b==null?0:baseCenter(b);this.name=name;this.motion=motion;
        studio=smart&&b!=null?new Studio(ctx,this,narration):null;
        paint.setTypeface(Typeface.DEFAULT_BOLD);
        for(int a:new int[]{1,3})try(java.io.DataInputStream in=new java.io.DataInputStream(
                new java.io.BufferedInputStream(ctx.getAssets().open("track"+a+".bin")))){
            for(int i=0;i<500;i++)track[a][i]=in.readShort();
        }
    }
    void plan(int total,short[] pcm){
        captions.align(pcm,total);
        actions=new int[total];
        if(studio!=null){studio.plan(total,pcm);return;}
        int mix=mixIndex(motion);
        if(mix<0){
            int pos=0,safe=safeFrames(motion);
            while(pos<total){
                int show=Math.min(total-pos,safe);
                if(total-pos>show&&total-pos-show<25)show-=25-(total-pos-show);
                java.util.Arrays.fill(actions,pos,pos+show,motion);pos+=show;
                if(pos<total&&photo!=null){
                    int gap=Math.min(36,(total-pos)/2);
                    if(total-pos-gap<20)gap=total-pos;
                    java.util.Arrays.fill(actions,pos,pos+gap,6);pos+=gap;
                }
            }
            return;
        }
        int[] sequence=TAKES[mix];
        int shots=total<100?1:total<200?2:total<300?3:total<425?4:total<550?5:6;
        int detail=photo!=null&&total>=180?Math.min(44,total/7):0;
        int insert=(shots+1)/2;
        int pos=0;
        for(int i=0;i<shots;i++){
            if(i==insert&&detail>0){
                java.util.Arrays.fill(actions,pos,pos+detail,6);pos+=detail;
            }
            int slot=i==shots-1&&shots>2?5:i;
            int a=sequence[slot];
            int end=(total-detail)*(i+1)/shots+(i>=insert?detail:0);
            if(i+1<shots){
                long best=Long.MAX_VALUE;int split=end;
                for(int f=end-8;f<=end+8;f++){
                    long energy=0;
                    for(int u=f*640-320;u<f*640+320;u+=4)energy+=Math.abs((int)pcm[u]);
                    // Prefer a quiet interval rather than an isolated low-energy frame.
                    for(int u=f*640-960;u<f*640+960;u+=12)energy+=Math.abs((int)pcm[u]);
                    long cost=energy+Math.abs(f-end)*2600L;
                    if(cost<best){best=cost;split=f;}
                }
                end=split;
            }
            // If a short thumbs-up take would overrun, hold the preceding pose longer.
            if(i+2==shots&&sequence[5]==4&&shots>2)end=Math.max(end,total-safeFrames(4));
            java.util.Arrays.fill(actions,pos,end,a);pos=end;
        }
    }
    static int safeFrames(int action){
        return action>=7?250:action==1?72:action==4?125:action==6?Integer.MAX_VALUE:217;
    }
    static float ease(float u){
        u=Math.min(1,Math.max(0,u));return u*u*(3-2*u);
    }
    float hand(int a,int axis){
        int i=(int)phase;float t=phase-i;
        int l=Math.max(0,i-1),r=Math.min(249,i+1),n=Math.min(249,i+2);
        short[] z=track[a];
        return ((1-t)*(z[2*l+axis]+2*z[2*i+axis]+z[2*r+axis])
            +t*(z[2*i+axis]+2*z[2*r+axis]+z[2*n+axis]))*.25f;
    }
    void place(float x,float bottom,float size,float alpha){
        alpha*=visibility;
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
        if(Math.hypot(xx-yy,2*xy)>.60*(xx+yy))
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
    void detail(float time){
        int index=(int)time;
        int l=index,r=index;
        while(l>0&&actions[l-1]==6)l--;
        while(r+1<actions.length&&actions[r+1]==6)r++;
        float t=(time-l)/Math.max(1,r-l);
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
    // Palm knuckle centroids sampled from the 25 fps action timeline. Hold the
    // display position while the hand enters or exits the presentation area.
    static final int[][] LEFT={{0,89,218},{42,95,214},{50,91,248},{58,87,264},{83,90,259},{108,87,267},{133,89,261},{158,96,260},{167,105,241},{175,93,268},{192,93,262},{250,93,262}};
    static final int[][] RIGHT={{0,320,279},{17,320,279},{25,318,286},{58,319,283},{67,322,289},{75,319,229},{83,326,298},{92,316,355},{117,316,350},{125,316,328},{133,313,340},{175,315,333},{250,315,333}};
    int[] draw(int[] pixels,float time,int total){
        int index=(int)time;
        int a=actions[index];
        if(studio!=null){
            studio.draw(pixels,time,index);
            captions.draw(c,time);
            frame.getPixels(pixels,0,720,0,0,720,1260);
            return pixels;
        }
        // Fade only the product across cuts. Never dissolve two faces together.
        int l=index,r=index;
        while(l>0&&index-l<5&&actions[l-1]==a)l--;
        while(r+1<total&&r-index<5&&actions[r+1]==a)r++;
        visibility=(l==0?1:ease((time-l)/4))*(r==total-1?1:ease((r+1-time)/4));
        if(a==6)detail(time);
        else{
            frame.setPixels(pixels,0,720,0,0,720,1260);
            if(photo==null){
                // Presenter-only: keep all gestures, omit the overlay and product cutaways.
            }else if(a>=7){
                if(a==7||a==8){
                    int[][] path=a==7?LEFT:RIGHT;
                    int k=1;
                    while(k<path.length-1&&phase>path[k][0])k++;
                    int[] p=path[k-1],q=path[k];
                    float t=ease((phase-p[0])/(q[0]-p[0]));
                    float x=p[1]+(q[1]-p[1])*t,y=p[2]+(q[2]-p[2])*t;
                    place(x+contact*106,y+2,106,1);
                }else if(a==9||a==10)place(352,300,126,1);
                else if(a==14)place(322,420,124,1);
                else if(a==15||a==16||a==17||a==18)place(216,a==18?510:492,124,1);
                else place(351,435,107,1);
            }else if(a==1||a==3){
                float t=Math.min(1,Math.max(0,(phase-(a==1?19:5))/8f));
                if(a==3)t*=Math.min(1,Math.max(0,(224-phase)/9f));
                float x=hand(a,0),y=hand(a,1);t=ease(t)*visibility;
                if(t>0){hands(a,x,y,t);foreground(pixels,a,x,y);}
            }else place(a==5?349:355,a==5?472:322,135,1);
            if(photo!=null&&!name.isEmpty()){
                paint.setTextSize(16);paint.setTextSize(Math.min(16,16*138/Math.max(1,paint.measureText(name))));paint.setTextAlign(Paint.Align.LEFT);
                float width=paint.measureText(name);
                paint.setColor(0xe0163e38);c.drawRoundRect(16,18,width+44,52,17,17,paint);
                paint.setColor(Color.WHITE);c.drawText(name,30,41,paint);
            }
        }
        captions.draw(c,time);
        frame.getPixels(pixels,0,720,0,0,720,1260);
        return pixels;
    }
}
