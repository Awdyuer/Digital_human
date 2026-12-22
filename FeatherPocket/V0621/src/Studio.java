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
    final boolean chair,brush;
    final float fx,fy;
    int[] begin,end;
    float anchorX,anchorY,anchorW;
    int previous=-1;
    final float[] bottom=new float[64];
    final boolean cutout;
    Studio(Product product,String narration){
        p=product;c=p.c;words=new Captions(narration);
        name=p.name.trim().isEmpty()?"商品展示":p.name.trim();
        String key=(name+" "+narration).toLowerCase(java.util.Locale.ROOT);
        chair=key.matches("(?s).*(折叠椅|露营椅|户外椅|camping chair|folding chair).*");
        brush=key.contains("牙刷")||key.contains("toothbrush");
        boolean ear=key.contains("耳机")||key.contains("airpod")||key.contains("earbud");
        boolean shoe=key.contains("鞋")||key.contains("sneaker");
        boolean lamp=key.contains("太阳能")||key.contains("solar");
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
    void stage(float center,float floor,float span,float height,boolean hero){
        float top=floor-(chair?65:34);
        grad(top,715,light,0xfffcfaf7);c.drawRect(-2,top,434,758,ink);
        if(!chair){
            float radius=hero?195:169;
            shadow(center,floor+52,radius+28,28,58);
            grad(floor+6,floor+61,0xffe1ded9,0xfffefcf9);
            c.drawRect(center-radius,floor,center+radius,floor+33,ink);
            c.drawOval(center-radius,floor+9,center+radius,floor+57,ink);
            grad(floor-26,floor+25,0xffedeae6,0xffffffff);
            c.drawOval(center-radius,floor-26,center+radius,floor+26,ink);
        }
        float scale=Math.min(span/display.getWidth(),height/display.getHeight());
        float w=display.getWidth()*scale,h=display.getHeight()*scale;
        float left=center-w/2;
        shadow(center+4,floor-2,w*.62f,chair?25:13,59);
        // Project the silhouette's low points onto the supporting plane.
        for(int k=0;k<64;k++){
            float gap=(1-bottom[k])*h;
            if(gap>(chair?h*.21f:Math.min(h*.07f,10)))continue;
            if(chair&&k>0&&k<63&&bottom[k]<Math.max(bottom[k-1],bottom[k+1]))continue;
            float sx=left+(k+.5f)*w/64;
            shadow(sx,floor-gap+1,chair?13:Math.max(7,w*.055f),chair?4:3,chair?86:40);
        }
        color(Color.WHITE);c.drawBitmap(display,null,new RectF(left,floor-h,left+w,floor),ink);
    }
    void detail(float t){
        grad(0,730,0xfffdfcf9,light);c.drawRect(-1,-1,433,758,ink);
        label(name,216,86,31,378,accent);
        label(feature,216,123,17,330,accent);
        float z=Product.ease((t-.14f)/.70f);
        float zoom=1+(brush?1.65f:1.04f)*z;
        float scale=Math.min(353f/item.getWidth(),365f/item.getHeight())*zoom;
        float w=item.getWidth()*scale,h=item.getHeight()*scale;
        float dx=Math.min(Math.max(0,w/2-189),Math.abs((fx-.5f)*w))*Math.signum(fx-.5f);
        float dy=Math.min(Math.max(0,h/2-196),Math.abs((fy-.5f)*h))*Math.signum(fy-.5f);
        c.save();Path path=new Path();path.addRoundRect(new RectF(20,155,412,567),22,22,Path.Direction.CW);
        c.clipPath(path);grad(155,567,light,0xfffdfbf7);c.drawRect(20,155,412,567,ink);
        float x=216-w/2-dx,y=361-h/2-dy;
        shadow(216,Math.min(561,y+h),w*.58f,14,74);
        color(Color.WHITE);c.drawBitmap(item,null,new RectF(x,y,x+w,y+h),ink);c.restore();
        color(accent);c.drawRoundRect(174,580,174+84*t,583,2,2,ink);
    }
    boolean hero(int i){
        int l=begin[i],r=end[i];
        return Product.mixIndex(p.motion)>=0 && l>0 && begin[l-1]==0 && r<p.actions.length && p.actions[l]!=6 && p.actions[l-1]!=6 && l<begin.length*.65f;
    }
    void draw(int[] pixels,float time,int i){
        int a=p.actions[i],l=begin[i],r=end[i];
        float t=Math.min(1,(time-l)/Math.max(1,r-l-1)),e=Product.ease(t);
        if(a==6){detail(t);return;}
        boolean hero=hero(i);
        if(hero){
            grad(0,530,0xfffffdfa,light);c.drawRect(-1,-1,433,758,ink);
            label(name,216,98,33,372,accent);
            if(brush){
                float side=Math.min(329+58*e,390f*item.getWidth()/item.getHeight()),h=side*item.getHeight()/item.getWidth();
                float left=(432-side)/2,top=347-h/2;
                color(0x2222433a);ink.setColorFilter(new PorterDuffColorFilter(0xff244d41,PorterDuff.Mode.SRC_IN));
                c.drawBitmap(item,null,new RectF(left+3,top+6,left+side+3,top+h+6),ink);
                ink.setColorFilter(null);color(Color.WHITE);
                c.drawBitmap(item,null,new RectF(left,top,left+side,top+h),ink);
            }else stage(208+16*e,547,310+40*e,351+30*e,true);
            return;
        }
        if(previous!=l){previous=l;anchorX=p.faceX;anchorY=p.faceY;anchorW=p.faceWidth;}
        source.setPixels(pixels,0,720,0,0,720,1260);
        float push=(r==p.actions.length?1-e:e);
        float scale=Math.max(1,Math.min(1.48f,103/Math.max(1,anchorW)))*(1+.048f*push);
        float dx=Math.max(432-432*scale,Math.min(0,216-anchorX*scale));
        float dy=Math.max(756-756*scale,Math.min(0,208-anchorY*scale));
        color(Color.WHITE);
        c.drawBitmap(source,null,new RectF(dx,dy,dx+432*scale,dy+756*scale),ink);
        float span=brush?277:chair?206:earSize();
        stage(216,556,span*(1+.04f*push),chair?224:206,false);
        color(accent);c.drawRoundRect(18,26,171,60,17,17,ink);
        label(name,94.5f,49,16,132,Color.WHITE);
    }
    float earSize(){return name.contains("耳机")?168:223;}
}
