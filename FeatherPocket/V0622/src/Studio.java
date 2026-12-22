package cn.feather.pocket;

import android.graphics.*;
import java.util.Arrays;

// Plan in the original 25 Hz audio clock. Camera and product paths use fractional time.
final class Studio {
    final Product p;
    final Canvas c;
    final Captions words;
    final Bitmap source=Bitmap.createBitmap(720,1260,Bitmap.Config.ARGB_8888);
    final Paint ink=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
    final Bitmap item,display;
    final String name,feature;
    final int accent,light;
    final boolean chair,brush,ear,shoe,lamp;
    Bitmap matte;
    final Canvas presenter=new Canvas(source);
    final Paint key=new Paint(Paint.FILTER_BITMAP_FLAG);
    final Paint daylight=new Paint(Paint.FILTER_BITMAP_FLAG);
    final Paint studioLight=new Paint(Paint.FILTER_BITMAP_FLAG);
    final Bitmap room,wide;
    final RoomShadow baseShade,detailShade;
    final float fx,fy;
    int[] begin,end;
    float anchorX,anchorY,anchorW;
    int previous=-1;
    final float[] bottom=new float[64];
    final boolean cutout;
    Studio(android.content.Context ctx,Product product,String narration)throws java.io.IOException{
        p=product;c=p.c;words=new Captions(narration);
        name=p.name.trim().isEmpty()?"商品展示":p.name.trim();
        String key=(name+" "+narration).toLowerCase(java.util.Locale.ROOT);
        chair=key.matches("(?s).*(折叠椅|露营椅|户外椅|camping chair|folding chair).*");
        brush=key.contains("牙刷")||key.contains("toothbrush");
        ear=key.contains("耳机")||key.contains("airpod")||key.contains("earbud");
        shoe=key.contains("鞋")||key.contains("sneaker");
        lamp=key.contains("太阳能")||key.contains("solar");
        item=trim(p.photo);
        cutout=(item.getPixel(0,0)>>>24)<128||(item.getPixel(item.getWidth()-1,0)>>>24)<128;
        if(cutout&&(brush||shoe&&Math.abs(p.rotation)<60)&&Math.abs(p.rotation)>12){
            Matrix m=new Matrix();m.setRotate(brush?p.rotation:p.rotation*.8f);
            display=trim(Bitmap.createBitmap(item,0,0,item.getWidth(),item.getHeight(),m,true));
        }else display=item;
        if(chair){accent=0xff364934;light=0xffe4eadb;feature="交叉支架";fx=.50f;fy=.73f;}
        else if(brush){accent=0xff00695e;light=0xffd1f2e9;feature="刷头细节";fx=.81f;fy=.18f;}
        else if(ear){accent=0xff254967;light=0xffcbdde9;feature="耳机细节";fx=.52f;fy=.30f;}
        else if(shoe){accent=0xff852637;light=0xfff7e0dc;feature="鞋面细节";fx=.56f;fy=.42f;}
        else if(lamp){accent=0xff745319;light=0xfff5e7ca;feature="灯面细节";fx=.47f;fy=.62f;}
        else{accent=0xff23534e;light=0xffd7eae7;feature="局部细节";fx=p.focusX;fy=p.focusY;}
        try(java.io.InputStream in=ctx.getAssets().open("studio.png")){room=BitmapFactory.decodeStream(in);}
        if(chair)try(java.io.InputStream in=ctx.getAssets().open("floor.png")){wide=BitmapFactory.decodeStream(in);}
        else wide=room;
        this.key.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.DST_IN));
        this.key.setColorFilter(new ColorMatrixColorFilter(new float[]{
            0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,1.10f,0,0,-12}));
        daylight.setColorFilter(new ColorMatrixColorFilter(new float[]{
            1.035f,0,0,0,5, 0,1.025f,0,0,3, 0,0,.995f,0,2, 0,0,0,1,0}));
        studioLight.setColorFilter(new ColorMatrixColorFilter(new float[]{
            1,0,0,0,3, 0,.993f,0,0,2, 0,0,.965f,0,1, 0,0,0,1,0}));
        baseShade=new RoomShadow(display);
        detailShade=item==display?baseShade:new RoomShadow(item);
        int w=display.getWidth(),h=display.getHeight();
        for(int i=0;i<bottom.length;i++){
            int x=Math.min(w-1,(int)((i+.5f)*w/bottom.length));
            for(int y=h-1;y>=0;y--)if((display.getPixel(x,y)>>>24)>120){bottom[i]=(y+1f)/h;break;}
        }
    }
    static Bitmap trim(Bitmap image){
        if(!image.hasAlpha())return image;
        int w=image.getWidth(),h=image.getHeight(),l=w,r=-1,t=h,b=-1;
        int[] row=new int[w];
        for(int y=0;y<h;y++){
            image.getPixels(row,0,w,0,y,w,1);
            for(int x=0;x<w;x++)if((row[x]>>>24)>60){
                l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=y;
            }
        }
        return r<l?image:Bitmap.createBitmap(image,l,t,r-l+1,b-t+1);
    }
    int cue(String pattern,int lo,int hi,int fallback){
        for(int i=0;i<words.lines.size();i++){
            int at=words.starts[i];
            if(at>=lo&&at<=hi&&words.lines.get(i).matches(pattern))return at;
        }
        return fallback;
    }
    int quiet(short[] pcm,int goal,int radius){
        long best=Long.MAX_VALUE;int split=goal;
        for(int f=goal-radius;f<=goal+radius;f++){
            long score=3000*Math.abs(goal-f);
            for(int i=Math.max(0,f*640-720);i<Math.min(pcm.length,f*640+720);i+=8)score+=Math.abs((int)pcm[i]);
            if(score<best){split=f;best=score;}
        }
        return split;
    }
    void plan(int total,short[] pcm){
        words.align(pcm,total);
        int mix=Product.mixIndex(p.motion);
        int[] seq=mix<0?null:Product.TAKES[mix];
        int start=total,stop=total;
        if(total>=125){
            int target=cue(".*(细节|特写|放大|鞋带|鞋面|耳塞|刷毛|刷头|支架|灯面|灯珠|纹理|接口|镜头拉近).*",
                total/5,total*3/4,total/2);
            start=quiet(pcm,target,4);
            int length=Math.min(94,Math.max(48,total/5));
            stop=Math.min(total-26,quiet(pcm,cue(".*(喜欢|尺码|下单|链接|选购|购买).*",start+48,start+length+12,start+length),4));
            Arrays.fill(p.actions,start,stop,6);
        }
        for(int part=0;part<2;part++){
            int pos=part==0?0:stop,limit=part==0?start:total;
            int shots=Math.max(1,Math.round((limit-pos)/98f));
            if(seq==null)shots=1;
            for(int k=0;k<shots;k++){
                int slot=part==0?Math.min(k,3):Math.max(1,6-shots+k);
                int action=seq==null?p.motion:seq[slot];
                if(chair&&seq!=null&&action>=11)action=part==0?7:10;
                int next=k==shots-1?limit:quiet(pcm,pos+(limit-pos)/(shots-k),6);
                Arrays.fill(p.actions,pos,next,action);pos=next;
            }
        }
        begin=new int[total];end=new int[total];
        for(int l=0,r;l<total;l=r){
            r=l+1;while(r<total&&p.actions[l]==p.actions[r])r++;
            Arrays.fill(begin,l,r,l);Arrays.fill(end,l,r,r);
        }
    }
    void color(int rgb){ink.setShader(null);ink.setColor(rgb);}
    void grad(float y,float end,int a,int b){
        color(Color.WHITE);ink.setShader(new LinearGradient(0,y,0,end,a,b,Shader.TileMode.CLAMP));
    }
    void label(String text,float x,float y,float size,float width,int rgb){
        color(rgb);ink.setTypeface(Typeface.DEFAULT_BOLD);ink.setTextAlign(Paint.Align.CENTER);
        ink.setTextSize(size);ink.setTextSize(Math.min(size,size*width/Math.max(1,ink.measureText(text))));
        c.drawText(text,x,y,ink);
    }
    void shadow(float x,float y,float rx,float ry,int alpha){
        c.save();c.translate(x,y);c.scale(rx,ry);color(Color.WHITE);
        ink.setShader(new RadialGradient(0,0,1,Color.argb(alpha,32,24,20),0x00181010,Shader.TileMode.CLAMP));
        c.drawCircle(0,0,1,ink);c.restore();
    }
    // Build a soft silhouette once. Project it onto the wood from the same left key as the room.
    static final class RoomShadow {
        final Bitmap alpha;
        RoomShadow(Bitmap image){
            float s=240f/Math.max(image.getWidth(),image.getHeight());
            Bitmap small=Bitmap.createBitmap(264,264,Bitmap.Config.ARGB_8888);
            Canvas m=new Canvas(small);
            m.drawBitmap(image,null,new RectF(12,12,252,252),new Paint(Paint.FILTER_BITMAP_FLAG));
            Paint blur=new Paint();blur.setMaskFilter(new BlurMaskFilter(7,BlurMaskFilter.Blur.NORMAL));
            int[] offset=new int[2];
            Bitmap soft=small.extractAlpha(blur,offset);
            m.drawColor(0,PorterDuff.Mode.CLEAR);
            m.drawBitmap(soft,offset[0],offset[1],new Paint());
            alpha=small.extractAlpha();small.recycle();soft.recycle();
        }
        void cast(Canvas canvas,Paint paint,float x,float y,float w,float h,boolean flat){
            canvas.save();
            canvas.translate(x+3,y+2);
            if(flat)canvas.translate(3,4);
            else{canvas.skew(-.65f,0);canvas.scale(1,.19f);}
            canvas.scale(w/240,h/240);
            canvas.drawBitmap(alpha,-12,-252,paint);
            canvas.restore();
        }
    }
    void backdrop(Bitmap plate,float horizon,boolean overhead){
        int split=Math.round(plate.getHeight()*(plate==room?.661f:.721f));
        if(overhead){
            c.drawBitmap(plate,new Rect(0,split+4,plate.getWidth(),plate.getHeight()),new RectF(-1,-1,433,757),null);
        }else{
            c.drawBitmap(plate,new Rect(0,0,plate.getWidth(),split),new RectF(-1,-1,433,horizon+1),studioLight);
            c.drawBitmap(plate,new Rect(0,split,plate.getWidth(),plate.getHeight()),new RectF(-1,horizon,433,758),studioLight);
        }
    }
    void product(Bitmap image,float center,float floor,float w,float h,boolean flat){
        float x=center-w/2;
        color(0x5738291e);
        (image==item?detailShade:baseShade).cast(c,ink,x,floor,w,h,flat);
        if(!flat){
            shadow(center+3,floor-1,w*.59f,Math.max(5,w*.059f),chair?54:82);
            for(int k=0;k<64;k++){
                float gap=(1-bottom[k])*h;
                if(gap>(chair?h*.22f:Math.min(h*.10f,10)))continue;
                if(chair&&k>0&&k<63&&bottom[k]<Math.max(bottom[k-1],bottom[k+1]))continue;
                float sx=x+(k+.5f)*w/64;
                shadow(sx+1,floor-gap+1,chair?12:Math.max(5,w*.055f),chair?4:3,chair?103:41);
            }
        }
        c.drawBitmap(image,null,new RectF(x,floor-h,x+w,floor),studioLight);
    }
    void talent(int shot,float push,boolean standing,float horizon){
        if(previous!=shot){previous=shot;anchorX=p.faceX;anchorY=p.faceY;anchorW=p.faceWidth;}
        presenter.drawBitmap(matte,null,new Rect(0,0,720,1260),key);
        float scale,dx,dy;
        if(standing){
            scale=.765f+.012f*push;
            dx=307-anchorX*scale;
            dy=569-753*scale;
            shadow(307,570,78,13,86);
            shadow(308,571,49,6,101);
        }else{
            scale=Math.max(1.02f,Math.min(1.92f,101/Math.max(1,anchorW)))*(1+.035f*push);
            dx=216-anchorX*scale;
            dy=Math.max(horizon-595*scale,Math.min(6,230-anchorY*scale));
            if(anchorW>108){
                dx=Math.max(432-432*scale,Math.min(0,dx));
                dy=Math.max(horizon-595*scale,Math.max(dy,49-(anchorY-1.55f*anchorW)*scale));
            }
        }
        c.save();
        if(!standing)c.clipRect(0,0,432,horizon);
        c.drawBitmap(source,null,new RectF(dx,dy,dx+432*scale,dy+756*scale),daylight);
        c.restore();
        if(!standing)shadow(227,horizon+2,176,19,36);
    }
    void badge(boolean close){
        String title=close?feature:name;
        ink.setTextSize(15);ink.setTypeface(Typeface.DEFAULT_BOLD);
        float width=Math.min(168,ink.measureText(title)+32);
        color(0xeefdf9f1);c.drawRoundRect(16,25,16+width,56,16,16,ink);
        color(accent);c.drawCircle(28,40.5f,3.5f,ink);
        label(title,21+width/2,46,15,width-28,0xff352e27);
    }
    void showcase(float t,boolean close){
        boolean flat=brush||close&&shoe;
        Bitmap image=flat?item:display;
        float z=close?Product.ease((t-.07f)/.81f):Product.ease(t);
        float normal=Math.min((flat?345:311)/ (float)image.getWidth(),(chair?367:339)/(float)image.getHeight());
        float w=image.getWidth()*normal,h=image.getHeight()*normal;
        float zoom=close?1.06f+(brush?1.65f:1.04f)*z:1+.095f*z;
        float cx=216,base=flat?360+h/2:chair?582:526;
        float tx=close?216+(fx-.5f)*w:216;
        float ty=close?base-(1-fy)*h:365;
        float shiftX=close?z*(216-tx):12*(z-.5f);
        float shiftY=close?z*(365-ty):0;
        float ox=Math.max(432*(1-zoom),Math.min(0,216*(1-zoom)+shiftX*zoom));
        float oy=Math.max(756*(1-zoom),Math.min(0,365*(1-zoom)+shiftY*zoom));
        c.save();c.translate(ox,oy);c.scale(zoom,zoom);
        backdrop(wide,chair?485:419,flat);
        product(image,cx,base,w,h,flat);c.restore();
        badge(close);
    }
    boolean hero(int i){
        int l=begin[i],r=end[i];
        return Product.mixIndex(p.motion)>=0 && l>0 && begin[l-1]==0 && r<p.actions.length && p.actions[l]!=6 && p.actions[l-1]!=6 && l<begin.length*.65f;
    }
    void draw(int[] pixels,float time,int i){
        int a=p.actions[i],l=begin[i],r=end[i];
        float t=Math.min(1,(time-l)/Math.max(1,r-l-1)),e=Product.ease(t);
        if(a==6||hero(i)){showcase(t,a==6);return;}
        source.setPixels(pixels,0,720,0,0,720,1260);
        boolean standing=chair&&a<=10;
        float horizon=standing?500:477;
        float push=(r==p.actions.length?1-e:e);
        backdrop(standing?wide:room,horizon,false);
        talent(l,push,standing,horizon);
        float span=ear?82:brush?166:shoe?189:lamp?144:standing?202:165;
        float height=standing?265:ear?86:lamp?183:185;
        float factor=Math.min(span/display.getWidth(),height/display.getHeight());
        product(display,standing?122:216,standing?591:551,display.getWidth()*factor,display.getHeight()*factor,false);
        badge(false);
    }
}
