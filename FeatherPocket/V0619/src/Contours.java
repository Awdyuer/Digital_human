package cn.feather.pocket;

// Refine the instance matte at source resolution, before LaMa. Never fill
// negative space by closing the entire mask (that joins crossing chair rods).
final class Contours {
    static int red(int c){return (c>>16)&255;}
    static int green(int c){return (c>>8)&255;}
    static int blue(int c){return c&255;}
    static int lum(int c){return (red(c)+2*green(c)+blue(c))/4;}
    static int high(int c){return Math.max(red(c),Math.max(green(c),blue(c)));}
    static int low(int c){return Math.min(red(c),Math.min(green(c),blue(c)));}
    static int clamp(int v){return Math.max(0,Math.min(255,v));}
    static int paint(int c,int a){return (c&0xffffff)|(clamp(a)<<24);}

    // Candidate holes need connected, relatively uniform background. Keep
    // isolated highlights, mesh, and narrow chrome strips out of the seeds.
    static boolean room(int c,boolean lower){
        int r=red(c),g=green(c),b=blue(c);
        return (!lower&&low(c)>176&&high(c)-low(c)<54&&r>=b-4)||
            (lower&&r>108&&r-b>=21&&r>=g+3&&g>=b-3&&r-b<84);
    }
    static void openings(int[] out,int[] rgb,int w,int h,int t,int bottom){
        int size=w*h;
        byte[] seen=new byte[size];
        int[] queue=new int[size];
        int limit=t+(bottom-t)*7/10;
        int removed=0,opaque=0;
        for(int k=0;k<size;k++){
            if((out[k]>>>24)>100)opaque++;
            if((out[k]>>>24)<12||!room(rgb[k],k/w>=limit))seen[k]=1;
        }
        for(int i=0;i<size;i++){
            if(seen[i]!=0)continue;
            queue[0]=i;seen[i]=2;
            int count=1,edge=0,warm=0,flat=0;
            for(int j=0;j<count;j++){
                int k=queue[j],x=k%w,y=k/w,c=rgb[k];
                if(red(c)-blue(c)>=10)warm++;
                if(x>1&&x<w-2&&y>1&&y<h-2&&
                   Math.abs(lum(rgb[k-2])-lum(rgb[k+2]))+Math.abs(lum(rgb[k-w*2])-lum(rgb[k+w*2]))<14)flat++;
                if((out[k]>>>24)<128)edge++;
                for(int d=0;d<4;d++){
                    int v=d==0?k-w:d==1?k+w:d==2?k-1:k+1;
                    if(v<0||v>=size||d==2&&x==0||d==3&&x==w-1)continue;
                    if((out[v]>>>24)<20){edge++;continue;}
                    if(seen[v]!=0)continue;
                    seen[v]=2;queue[count++]=v;
                }
            }
            if(count<Math.max(18,opaque/6500)||count>opaque*.22||flat<count*.20||
               warm<count*.30&&edge<count*.055||removed+count>opaque*.33)continue;
            for(int j=0;j<count;j++)out[queue[j]]=0;
            removed+=count;
        }
    }

    static void refine(int[] out,int[] rgb,int w,int h,int l,int t,int r,int bottom,
                       boolean seat,boolean white,boolean panel){
        if(w<12||h<12||w*h>1800000)return;
        int darkCount=0,total=0;
        for(int i=0;i<out.length;i++)if((out[i]>>>24)>155){
            total++;if(lum(rgb[i])<124)darkCount++;
        }
        // Do not key out light upholstery or wood on a predominantly light item.
        if(seat&&darkCount<total*.55)return;
        if(seat&&!white)openings(out,rgb,w,h,t,bottom);
        int[] old=out.clone();
        int[] axis={1,w,w+1,w-1};
        for(int y=t;y<=bottom;y++)for(int x=l;x<=r;x++){
            int k=y*w+x,c=rgb[k],a=old[k]>>>24;
            boolean inside=x>=3&&x<w-3&&y>=3&&y<h-3;
            if(white&&seat&&inside&&high(c)<126&&a<220){
                // Restore a missing thin stroke only between aligned dark anchors.
                for(int step:axis){
                    if((old[k-step*3]>>>24)>185&&(old[k+step*3]>>>24)>185&&
                       high(rgb[k-step])<145&&high(rgb[k+step])<145&&
                       high(rgb[k-2*step])<145&&high(rgb[k+2*step])<145){
                        a=255;break;
                    }
                }
            }
            if(a==0)continue;
            if(white&&seat){
                // Estimate coverage against white and undo the white matte.
                int v=lum(c);
                if(v>85&&high(c)-low(c)<42&&inside){
                    int dark=255,pale=0;
                    for(int step:axis)for(int sign=-1;sign<=1;sign+=2){
                        int q=k+sign*step;
                        if((old[q]>>>24)>140)dark=Math.min(dark,lum(rgb[q]));
                        pale=Math.max(pale,lum(rgb[q+sign*step]));
                    }
                    if(pale>210&&dark<85){
                        a=Math.min(a,clamp((251-v)*255/(251-dark)));
                        c=rgbColor(dark,dark,dark);
                    }else if(v>187&&pale>211)a=0;
                }
            }else if(seat&&inside){
                int empty=0,solid=0;
                for(int step:axis)for(int sign=-1;sign<=1;sign+=2){
                    int q=k+step*sign;
                    if((old[q]>>>24)<28)empty++;
                    if((old[q]>>>24)>135)solid++;
                }
                if(empty>0&&low(c)>167&&y<t+(bottom-t)*7/10&&red(c)>=blue(c)-3)a=Math.min(a,Math.max(0,(204-low(c))*6));
                if(y<t+(bottom-t)*73/100&&low(c)>134&&high(c)-low(c)<60){
                    boolean outside=false,colored=false;
                    for(int step:axis)for(int sign=-1;sign<=1;sign+=2){
                        int q=k+3*step*sign;
                        if((old[q]>>>24)<30)outside=true;
                        if((old[q]>>>24)>120&&high(rgb[q])-low(rgb[q])>78)colored=true;
                    }
                    if(outside&&colored)a=0;
                }
                if(a<60&&solid==0)a=0;
                if(a>100&&high(c)<121&&solid>=4)a=255;
            }else if(panel&&a<245){
                a=clamp((a-26)*255/200);
            }
            out[k]=a<20?0:paint(c,a);
        }
        if(seat&&!white||panel)soften(out,old,w,h,l,t,r,bottom);
    }

    // Antialias hard cut boundaries with foreground colours only. Keep
    // one-pixel lines if supported on opposite sides of the centre pixel.
    static void soften(int[] out,int[] prev,int w,int h,int l,int t,int r,int bottom){
        System.arraycopy(out,0,prev,0,out.length);
        int[] axis={1,w,w+1,w-1};
        for(int y=Math.max(1,t);y<=Math.min(bottom,h-2);y++)
            for(int x=Math.max(1,l);x<=Math.min(r,w-2);x++){
                int k=y*w+x,c=prev[k],a=c>>>24;
                int sum=0,near=0,best=0;
                boolean line=false;
                for(int step:axis){
                    int p=prev[k-step],q=prev[k+step];
                    int u=p>>>24,v=q>>>24;
                    if(u>112&&v>112)line=true;
                    if(u>112)near++;
                    if(v>112)near++;
                    if(u>(best>>>24))best=p;
                    if(v>(best>>>24))best=q;
                    sum+=(u+v)*(step==1||step==w?2:1);
                }
                if(near==0&&a<200||near<=2&&!line&&low(c)>160){out[k]=0;continue;}
                if(near==8||near<3||a==0&&near==3&&sum<950)continue;
                int coverage=(a*6+sum)/18;
                if(a==0)out[k]=paint(best,coverage);
                else if(!line||near>=4)out[k]=paint(c,coverage);
            }
    }
    static int rgbColor(int r,int g,int b){return (r<<16)|(g<<8)|b;}
}
