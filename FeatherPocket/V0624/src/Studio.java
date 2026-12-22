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
        item=project(trim(p.photo),0,0);
        cutout=(item.getPixel(0,0)>>>24)<128||(item.getPixel(item.getWidth()-1,0)>>>24)<128;
        Bitmap oriented;
        if(cutout&&(brush||shoe&&Math.abs(p.rotation)<60)&&Math.abs(p.rotation)>12){
            Matrix m=new Matrix();m.setRotate(brush?p.rotation:p.rotation*.965f);
            oriented=trim(Bitmap.createBitmap(item,0,0,item.getWidth(),item.getHeight(),m,true));
        }else oriented=item;
        display=cutout?project(oriented,shoe?.046f:chair?.029f:brush?.012f:.019f,shoe?.018f:0):oriented;
        contact=new Contact(display,chair,shoe,brush);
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
    }
    // Bake a shallow keystone and a daylight gradient once per product.
    static Bitmap project(Bitmap src,float inset,float depth){
        int w=src.getWidth(),h=src.getHeight();
        Bitmap out=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
        Matrix transform=new Matrix();
        transform.setPolyToPoly(new float[]{0,0,w,0,w,h,0,h},0,
            new float[]{inset*w,0,w-inset*w,0,w,h-h*depth,0,h},0,4);
        Canvas m=new Canvas(out);
        m.drawBitmap(src,transform,new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG));
        Paint light=new Paint();
        light.setXfermode(new PorterDuffXfermode(PorterDuff.Mode.SRC_ATOP));
        light.setShader(new LinearGradient(0,0,w,h*.62f,new int[]{0x1affedcd,0x00fff2d9,0x1c291e1b},new float[]{0,.46f,1},Shader.TileMode.CLAMP));
        m.drawRect(0,0,w,h,light);
        light.setShader(new LinearGradient(0,h*.78f,0,h,0x00ffc28b,0x18f3b276,Shader.TileMode.CLAMP));
        m.drawRect(0,0,w,h,light);
        return out;
    }
    // Contact atlas in object coordinates. Separate legs keep independent depths.
    static final class Contact {
        final Bitmap alpha;
        Contact(Bitmap img,boolean feet,boolean sole,boolean slim){
            int w=384,h=Math.max(48,Math.min(640,Math.round(w*img.getHeight()/(float)img.getWidth())));
            Bitmap map=Bitmap.createBitmap(w+96,h+96,Bitmap.Config.ARGB_8888);
            Canvas m=new Canvas(map);
            Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
            m.drawBitmap(img,null,new Rect(48,48,48+w,48+h),pen);
            int[] pix=new int[map.getWidth()*map.getHeight()];
            map.getPixels(pix,0,w+96,0,0,w+96,h+96);
            int[] bottom=new int[w];
            int low=0;
            for(int x=0;x<w;x++)for(int y=h-1;y>=0;y--){
                if((pix[(48+y)*(w+96)+48+x]>>>24)>128){bottom[x]=y+1;low=Math.max(low,y+1);break;}
            }
            // A rear foot can be higher than a diagonal strut at the same x.
            int[] rear=new int[w];
            if(feet)for(int x=0;x<w;x++){
                int gap=0;
                for(int y=bottom[x]-2;y>low-h*.28f;y--){
                    if((pix[(48+y)*(w+96)+48+x]>>>24)<=128){gap++;continue;}
                    if(gap>=12&&y<low-h*.12f){rear[x]=y+1;break;}
                    gap=0;
                }
            }
            map.eraseColor(0);
            m.translate(48,48);
            pen.setColor(Color.BLACK);
            for(int pass=0;pass<2;pass++){
                pen.setMaskFilter(new BlurMaskFilter(pass==0?8:2,BlurMaskFilter.Blur.NORMAL));
                if(feet){
                    for(int[] edge:new int[][]{bottom,rear}){
                        for(int x=0;x<w;x++){
                            int y=edge[x];
                            if(y==0||y<low-h*.27f)continue;
                            int count=0,sum=0;
                            boolean peak=true;
                            for(int i=Math.max(0,x-16);i<=Math.min(w-1,x+16);i++){
                                if(edge[i]>y||edge[i]==y&&i<x){peak=false;break;}
                                if(y-edge[i]<5){count++;sum+=i;}
                            }
                            if(!peak||count<(edge==rear?10:3))continue;
                            float mid=sum/(float)count;
                            float rx=pass==0?20:11,ry=pass==0?6:3;
                            m.drawOval(mid-rx,y-ry-1,mid+rx,y+ry-1,pen);
                        }
                    }
                }else{
                    Path path=new Path();
                    for(int x=0;x<w;x++){
                        int y=bottom[x];
                        float fall=sole?.29f:slim?.38f:.105f;
                        float strength=Math.min(1,Math.max(0,1-(low-y)/(fall*h)));
                        if(sole&&x>w*.38f&&x<w*.93f&&y>low-h*.32f)strength=Math.max(.74f,strength);
                        if(strength==0||y==0)continue;
                        float d=(pass==0?15:5)*strength;
                        path.addRect(x,y-d*1.7f,x+1,y+d*.75f,Path.Direction.CW);
                    }
                    // Blur the merged path once so adjacent strips cannot darken each other.
                    m.drawPath(path,pen);
                }
            }
            alpha=map.extractAlpha();map.recycle();
        }
        void draw(Canvas c,Paint paint,float x,float y,float w,float h){
            float px=w/384,py=h/(alpha.getHeight()-96);
            c.drawBitmap(alpha,null,new RectF(x-48*px,y-h-48*py,x+w+48*px,y+48*py),paint);
        }
    }
    final Contact contact;
    final Bitmap fingers=Bitmap.createBitmap(720,440,Bitmap.Config.ARGB_8888);
    final int[] skin=new int[720*440];
    final Paint skinInk=new Paint(Paint.FILTER_BITMAP_FLAG);
    final Paint handShade=new Paint(Paint.FILTER_BITMAP_FLAG);
    final RectF handBox=new RectF();
    boolean reaches;
    // Only the reaching take crosses the desk. The pointing take remains behind it.
    // Key skin in the interpolated source, before the torso is cropped at the table.
    void handLayer(int a,int[] pixels,float dx,float dy,float scale){
        reaches=false;
        if(a!=14)return;
        // Use the same 24 Hz source clock as Motion.sample. Outside this interval
        // the wrist rests behind the desk, with a visible gap below the sleeve.
        float frame=p.phase*24/25;
        float reach=Product.ease(Math.min((frame-36)/5,(165-frame)/5));
        if(reach<=0)return;
        int n=0;
        for(int y=0;y<440;y++){
            int row=(y+700)*720;
            for(int x=0;x<720;x++){
                int rgb=pixels[row+x],r=Color.red(rgb),g=Color.green(rgb),b=Color.blue(rgb);
                int opacity=Math.min(255,Math.min((r-g-12)*16,(r-b-12)*12));
                opacity=Math.min(opacity,Math.min((r-65)*6,(y-5)*12));
                opacity=Math.min(opacity,Math.min((367-y)*18,(x-235)*10));
                opacity=Math.min(opacity,(x-345)*10);
                opacity=Math.round(opacity*reach);
                skin[y*720+x]=opacity>0?(rgb&0xffffff)|(opacity<<24):0;
                if(opacity>128)n++;
            }
        }
        if(n<120)return;
        fingers.setPixels(skin,0,720,0,0,720,440);
        handBox.set(dx,dy+420*scale,dx+432*scale,dy+684*scale);
        reaches=true;
    }
    void foreground(float horizon){
        if(!reaches)return;
        c.save();
        c.clipRect(0,horizon-110,432,560);
        handShade.setColorFilter(new PorterDuffColorFilter(0xff301f16,PorterDuff.Mode.SRC_IN));
        // A short soft shadow moves with the palm across the product and tabletop.
        for(int i=0;i<5;i++){
            c.save();c.translate(2+i*1.6f,4+i*2.2f);handShade.setAlpha(11);
            c.drawBitmap(fingers,null,handBox,handShade);c.restore();
        }
        skinInk.setColorFilter(daylight.getColorFilter());
        c.drawBitmap(fingers,null,handBox,skinInk);
        c.restore();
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
                if(lamp&&seq!=null&&action==12&&pos==0)action=14;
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
            canvas.translate(x+1,y+1);
            if(flat)canvas.translate(2,3);
            else{canvas.skew(-.84f,0);canvas.scale(1,.24f);}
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
        color(flat?0x6733261a:chair?0x42302319:0x48312418);
        (image==item?detailShade:baseShade).cast(c,ink,x,floor,w,h,flat);
        if(!flat||image==display){
            if(!chair&&!brush)shadow(center+4,floor-h*(shoe?.084f:.024f),w*.59f,Math.max(6,w*(shoe?.094f:.066f)),64);
            color(chair?0x94211812:0x9e281914);
            contact.draw(c,ink,x,floor,w,h);
        }
        c.drawBitmap(image,null,new RectF(x,floor-h,x+w,floor),studioLight);
    }
    void talent(int[] pixels,int a,int shot,float push,boolean standing,float horizon){
        if(previous!=shot){previous=shot;anchorX=p.faceX;anchorY=p.faceY;anchorW=p.faceWidth;}
        presenter.drawBitmap(matte,null,new Rect(0,0,720,1260),key);
        float scale,dx,dy;
        if(standing){
            scale=.765f+.012f*push;
            dx=307-anchorX*scale;
            dy=569-753*scale;
            shadow(328,563,94,15,66);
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
        if(a==14){
            scale=1.025f+.018f*push;
            dx=216-anchorX*scale;
            dy=horizon-572*scale;
        }
        handLayer(a,pixels,dx,dy,scale);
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
        talent(pixels,a,l,push,standing,horizon);
        float span=ear?82:brush?166:shoe?189:lamp?144:standing?202:165;
        float height=standing?265:ear?86:lamp?183:185;
        float factor=Math.min(span/display.getWidth(),height/display.getHeight());
        float cx=standing?122:lamp?229:216;
        float foot=standing?591:brush?534:lamp?553:549;
        product(display,cx,foot,display.getWidth()*factor,display.getHeight()*factor,brush);
        foreground(horizon);
        badge(false);
    }
}
