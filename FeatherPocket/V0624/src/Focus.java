package cn.feather.pocket;

import android.content.Context;
import android.graphics.*;


final class Focus {
    static int low(int c){return Math.min(Color.red(c),Math.min(Color.green(c),Color.blue(c)));}
    static int high(int c){return Math.max(Color.red(c),Math.max(Color.green(c),Color.blue(c)));}
    static void trimInset(Bitmap b,Rect r){
        int w=r.width(),h=r.height();
        int[] col=new int[h];int best=0,at=w;
        for(int x=w*6/10;x<w*85/100;x+=2){
            b.getPixels(col,0,1,x,r.top,1,h);
            int score=0;
            for(int c:col)if(low(c)>232)score++;
            if(score>best){best=score;at=x;}
        }
        if(best>h*.32)r.right=at;
        else if(best>h*.16&&at>w*.66)r.right=at;
    }
    // Remove weak mask spill beyond the opaque kit while keeping antialiased edges.
    static Bitmap trimHaze(Bitmap b){
        int w=b.getWidth(),h=b.getHeight(),x0=w,x1=-1,y0=h,y1=-1;
        int[] line=new int[w];
        for(int y=0;y<h;y++){
            b.getPixels(line,0,w,0,y,w,1);
            for(int x=0;x<w;x++)if((line[x]>>>24)>=180){
                x0=Math.min(x,x0);x1=Math.max(x,x1);y0=Math.min(y,y0);y1=y;
            }
        }
        if(x1-x0<w*.8||y1-y0<h*.8)return b;
        int pad=Math.max(2,Math.min(w,h)/150);
        int l=Math.max(0,x0-pad),t=Math.max(0,y0-pad);
        return Bitmap.createBitmap(b,l,t,Math.min(w,x1+pad+1)-l,Math.min(h,y1+pad+1)-t);
    }
    static Bitmap retry(Context c,Bitmap source)throws Exception{
        int w=source.getWidth(),h=source.getHeight(),pad=Math.max(w,h)/10;
        Bitmap b=Bitmap.createBitmap(w+2*pad,h+2*pad,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(b);canvas.drawColor(Color.LTGRAY);
        canvas.drawBitmap(source,pad,pad,null);
        Bitmap cut=Vision.isolate(c,b);
        return cut==b||cut.getHeight()>h||cut.getWidth()>w?null:cut;
    }
    // Look for two matching silhouettes against a light background.
    static int repeated(int[] px,int w,int h){
        int step=Math.max(2,w/180),shift=0;double best=.54;
        for(int dx=w/3;dx<w*.57;dx+=2){
            int same=0,total=0;
            for(int y=h/12;y<h*9/10;y+=step)for(int x=0;x<w-dx;x+=step){
                boolean a=high(px[y*w+x])<112,b=high(px[y*w+x+dx])<112;
                if(a||b)total++;
                if(a&&b)same++;
            }
            if(total>0&&same>best*total){best=same/(double)total;shift=dx;}
        }
        return shift;
    }
    static Bitmap clean(Bitmap src,int[] p,int w,int h,Shop page){
        if(w<100||h<100||p.length>1600000)return null;
        int[] raw=new int[p.length];src.getPixels(raw,0,w,0,0,w,h);
        int bright=0,dark=0;
        for(int c:raw){if(low(c)>220)bright++;if(high(c)<95)dark++;}
        String kind=page.product();
        int shift=kind.equals("折叠椅")&&bright>p.length*.33&&dark>p.length*.14?repeated(raw,w,h):0;
        if(kind.equals("太阳能灯")&&page.photoLabels.size()==1&&page.region!=null){
            Rect printed=page.photoLabels.get(0);
            for(Rect other:page.boxes){
                if(other.centerX()<printed.left&&Math.abs(other.centerY()-printed.centerY())<h*.04&&
                   printed.centerX()-other.centerX()>w*.36&&printed.centerX()-other.centerX()<w*.57&&
                   other.width()>printed.width()*.5){page.photoLabels.add(other);break;}
            }
        }
        if(kind.equals("太阳能灯")&&page.photoLabels.size()>=2&&page.region!=null){
            Rect first=page.photoLabels.get(0),second=page.photoLabels.get(1);
            int delta=Math.abs(first.centerX()-second.centerX());
            if(Math.abs(first.centerY()-second.centerY())<h*.08&&delta>w*.33&&delta<w*.63&&first.centerY()-page.region.top>h*.65){
                // Repeated printed labels in a side-by-side product poster. Prefer the unit away from the live overlay.

                int middle=(first.centerX()+second.centerX())/2-page.region.left;
                int start=Math.max(0,middle+delta/7),end=Math.min(w,start+delta*95/100);
                int face=0;
                // Find the horizontal dark rim below the blue panel.
                for(int y=h*30/100;y<h/2;y++){
                    int rim=0;
                    for(int x=start;x<end;x++){
                        int c=raw[y*w+x];
                        if(high(c)<95&&high(c)-low(c)<30)rim++;
                    }
                    if(rim>(end-start)*.42){face=y;break;}
                }
                for(int y=0;y<h;y++){
                    int left=start+w/80+(h-y)*w/18/h,right=end-w/95+(h-y)*w/20/h;
                    for(int x=0;x<w;x++){
                        int i=y*w+x;
                        if(x<left||x>=right||y<face-(x-left)/16||y>h*.961||y<h*.12&&Color.red(raw[i])>200&&Color.blue(raw[i])<85)p[i]=0;
                        else if(y>h*.11&&y<h*.91&&x>left+w*.035&&x<right-w*.04)p[i]=raw[i];
                    }
                }
                page.note="\n并排展示，已选取单件";
            }
        }
        if(shift>0){
            // Keep a single copy. Match dark pixels with a neighbourhood on its twin.
            int tolerance=Math.max(4,w/70);
            // Match the upper backs separately from the feet. Nearby chairs may differ in scale.
            int offset=shift;
            for(int y=h/9;y<h/4;y++){
                int first=-1;
                for(int x=0;x<w;x++){
                    if(high(raw[y*w+x])<90){
                        if(first<0)first=x;
                        else if(x>first+shift*.89&&high(raw[y*w+x-1])>=90){offset=x-first;break;}
                    }
                }
                if(offset!=shift)break;
            }
            for(int y=0;y<h;y++){
                int right=0;
                int row=Math.max(0,y-(int)(h*.018*Math.min(1,y/(h*.6))));
                int displacement=offset+(int)(w*.026*Math.sin(Math.PI*y/h));
                for(int x=w-1;x>w/2;x--)if(high(raw[row*w+x])<110&&x<w-3){right=x;break;}
                int end=right-displacement;
                if(y>h*.55&&y<h*.75)end=Math.max(end,offset+(int)(w*(.15-(y/(double)h-.55)*.7)));
                if(y>h*.38&&y<h*.66)end=Math.min(end,offset+w/9);
                for(int x=0;x<w;x++){
                    int k=y*w+x;
                    if(x>Math.min(w-offset-1,end+tolerance/2)||high(raw[k])>201){p[k]=0;continue;}
                    if(x>offset&&y>h*.70){
                        boolean match=false;
                        for(int z=Math.max(0,x+displacement-tolerance);z<Math.min(w,x+displacement+tolerance);z++)
                            if(high(raw[row*w+z])<140){match=true;break;}
                        if(!match){p[k]=0;continue;}
                    }
                    if(high(raw[k])<120)p[k]=raw[k];
                }
            }
            page.note="\n检测到重复展示，已优先保留单件，请核对边缘";
        }
        if(kind.matches("椅套|办公椅")&&h>w){
            // Keep the neutral metal support between the seat and the wheel assembly.
            for(int y=h*3/4;y<h*86/100;y++)for(int x=w*45/100;x<w*59/100;x++){
                int i=y*w+x;
                if(high(raw[i])-low(raw[i])<21)p[i]=raw[i];
            }
        }
        // Drop isolated labels. Retain fine supports close to the main foreground.
        int[] q=new int[p.length],ids=new int[p.length],sizes=new int[p.length/4+2];
        int count=0,max=0;
        for(int i=0;i<p.length;i++){
            if(ids[i]!=0||(p[i]>>>24)<66)continue;
            if(++count>=sizes.length)return null;
            int tail=1;q[0]=i;ids[i]=count;
            for(int j=0;j<tail;j++){
                int v=q[j],x=v%w;
                for(int yy=v-w;yy<=v+w;yy+=w){
                    if(yy<0||yy>=p.length)continue;
                    for(int u=yy-(x>0?1:0);u<=yy+(x<w-1?1:0);u++)
                        if(ids[u]==0&&(p[u]>>>24)>=66){ids[u]=count;q[tail++]=u;}
                }
            }
            sizes[count]=tail;
            if(tail>max){max=tail;}
        }
        if(max<p.length*.035)return null;
        int l=w,r=-1,t=h,b=-1;
        for(int i=0;i<p.length;i++){
            if(sizes[ids[i]]<max*(shift==0?.037:.01)){p[i]=0;continue;}
            int x=i%w,y=i/w;
            l=Math.min(x,l);r=Math.max(x,r);t=Math.min(y,t);b=Math.max(y,b);
        }
        return Bitmap.createBitmap(p,t*w+l,w,r-l+1,b-t+1,Bitmap.Config.ARGB_8888);
    }
}
