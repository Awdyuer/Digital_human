package cn.feather.pocket;

import android.content.res.AssetManager;
import android.graphics.*;
import java.io.*;

final class LipGuide {
    final float[] rest;
    final int side=96;
    final int[] lips=new int[side*side];
    boolean ready;
    double referenceTurn,refRoll,cs=1,sn;
    final float[] geometry=new float[1000];
    void pose(float angle){
        double delta=angle-refRoll;
        cs=Math.cos(delta);sn=Math.sin(delta);
    }

    LipGuide(short[] pcm){
        rest=new float[(pcm.length+639)/640];
        // Detect continuous quiet intervals at 10 ms resolution. Preserve
        // plosive closures and brief within-word gaps.
        int blocks=(pcm.length+159)/160;
        double[] level=new double[blocks];
        double peak=0;
        for(int i=0;i<blocks;i++){
            int end=Math.min(pcm.length,(i+1)*160);
            for(int k=i*160;k<end;k++)level[i]+=(double)pcm[k]*pcm[k];
            level[i]=Math.sqrt(level[i]/(end-i));
            peak=Math.max(peak,level[i]);
        }
        double gate=Math.max(12,Math.min(380,peak*.026));
        for(int i=0;i<blocks;){
            if(level[i]>gate){i++;continue;}
            int begin=i;
            while(i<blocks&&level[i]<=gate)i++;
            if(i-begin<12&&begin!=0&&i!=blocks)continue;
            for(int f=begin/4;f<rest.length&&4*f+2<i;f++){
                int mid=4*f+2;
                float in=begin==0?1:(mid-begin+1)/3.5f;
                float out=i==blocks?1:(i-mid+1)/3.5f;
                float t=Math.max(0,Math.min(1,Math.min(in,out)));
                rest[f]=t*t*(3-2*t);
            }
        }
    }

    // Verified relaxed lips from the same presenter, recorded at each
    // template's scale. The eyes and head keep moving on the live frame.
    void load(AssetManager assets,int action)throws IOException{
        ready=false;
        if(action>=0)try(DataInputStream meta=new DataInputStream(new BufferedInputStream(assets.open("face"+action+".dat")))){
            refRoll=meta.readFloat();
            for(int i=0;i<geometry.length;i++)geometry[i]=meta.readFloat();
        }
        int[] neutral={0,0,143,215,248,197};
        int at=action<0||action>=7?0:neutral[action];
        at-=(at+12)/25;
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(
                assets.open(action>=7?"rest"+action+".bin":action<0?"host.bin":"action"+action+".bin")))){
            for(int i=0;i<at;i++){
                int bytes=in.readInt()+20;
                while(bytes>0){
                    int skipped=in.skipBytes(bytes);
                    if(skipped==0)throw new EOFException();
                    bytes-=skipped;
                }
            }
            byte[] jpeg=new byte[in.readInt()];
            int left=in.readInt();in.readInt();
            int w=in.readInt(),mx=in.readInt(),my=in.readInt();
            referenceTurn=Math.max(-1,Math.min(1,((mx-left)/(double)w-.5)/.18));
            in.readFully(jpeg);
            Bitmap src=BitmapFactory.decodeByteArray(jpeg,0,jpeg.length);
            Bitmap ref=Bitmap.createBitmap(side,side,Bitmap.Config.ARGB_8888);
            float scale=side/(float)w;
            Canvas c=new Canvas(ref);
            c.translate(side*.5f,side*.5f);c.scale(scale,scale);
            c.drawBitmap(src,-mx,-my,new Paint(Paint.FILTER_BITMAP_FLAG));
            ref.getPixels(lips,0,side,0,0,side,side);
            src.recycle();ref.recycle();ready=true;
        }
    }
    int color(int x,int y,int width,double turn){
        double rx=x*cs+y*sn,ry=y*cs-x*sn;
        double skew=Math.max(-.32,Math.min(.32,(turn-referenceTurn)*.29));
        double u=Math.max(0,Math.min(side-1.001,side*.5-.5+(rx+.5)*side/width*(1+skew*Math.signum(rx))));
        double v=Math.max(0,Math.min(side-1.001,side*.5-.5+(ry+.5)*side/width));
        int k=(int)v*side+(int)u;u-=(int)u;v-=(int)v;
        int color=0xff000000;
        for(int b=0;b<=16;b+=8){
            double top=(1-u)*((lips[k]>>b)&255)+u*((lips[k+1]>>b)&255);
            double bottom=(1-u)*((lips[k+side]>>b)&255)+u*((lips[k+side+1]>>b)&255);
            color|=(int)Math.round(top*(1-v)+bottom*v)<<b;
        }
        return color;
    }
}
