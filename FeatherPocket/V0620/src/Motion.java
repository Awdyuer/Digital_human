package cn.feather.pocket;
import android.content.res.AssetManager;
import android.graphics.*;
import java.io.*;

// Actions have 240 distinct frames. Warp both neighbours onto the same time plane.
// Keep only two decoded source images, independent of export length.
final class Motion implements Closeable {
    static final int COLS=45,ROWS=79,N=(COLS+1)*(ROWS+1)*2;
    final byte[] vectors=new byte[N*2],jpeg=new byte[512*1024];
    final float[] mesh=new float[N],pose=new float[4];
    final Bitmap result=Bitmap.createBitmap(720,1260,Bitmap.Config.ARGB_8888);
    final Canvas canvas=new Canvas(result);
    final Paint paint=new Paint(Paint.FILTER_BITMAP_FLAG);
    DataInputStream images,flow;
    Bitmap a,b;
    int pos,x,y,w,mx,my;
    int[] first=new int[5],second=new int[5];
    static void skip(DataInputStream f,int count)throws IOException{
        while(count>0){int n=f.skipBytes(count);if(n<=0)throw new EOFException();count-=n;}
    }
    Bitmap read(int[] data)throws IOException{
        int n=images.readInt();
        for(int i=0;i<5;i++)data[i]=images.readInt();
        images.readFully(jpeg,0,n);
        return BitmapFactory.decodeByteArray(jpeg,0,n);
    }
    void open(AssetManager assets,int action,int start)throws IOException{
        reset();
        images=new DataInputStream(new BufferedInputStream(assets.open("action"+action+".bin")));
        flow=new DataInputStream(new BufferedInputStream(assets.open("warp"+action+".bin")));
        for(int i=0;i<start;i++)skip(images,images.readInt()+20);
        skip(flow,start*vectors.length);
        pos=start;a=read(first);b=read(second);flow.readFully(vectors);
    }
    void warp(Bitmap src,int off,float t,int alpha){
        int i=0;
        for(int r=0;r<=ROWS;r++)for(int c=0;c<=COLS;c++){
            mesh[i]=c*16f+vectors[off+i]*t*.25f;i++;
            mesh[i]=r*(1260f/ROWS)+vectors[off+i]*t*.25f;i++;
        }
        paint.setAlpha(alpha);canvas.drawBitmapMesh(src,COLS,ROWS,mesh,0,null,0,paint);
    }
    static int original(int k){return k+k/24+(k%24>=13?1:0);}
    int lerp(int k,float t){return Math.round(first[k]+(second[k]-first[k])*t);}
    Bitmap sample(float time,float[] geo)throws IOException{
        float f=Math.min(239,time*24f/25f);
        while(pos<238&&pos+1<=f){
            a.recycle();a=b;int[] tmp=first;first=second;second=tmp;
            b=read(second);flow.readFully(vectors);pos++;
        }
        float t=f-pos;
        x=lerp(0,t);y=lerp(1,t);w=lerp(2,t);mx=lerp(3,t);my=lerp(4,t);
        int left=original(pos)*4,right=original(pos+1)*4;
        for(int i=0;i<4;i++)pose[i]=geo[left+i]*(1-t)+geo[right+i]*t;
        if(t<.001)return a;
        if(t>.999)return b;
        warp(a,0,t,255);
        warp(b,N,1-t,Math.round(255*t*t*(3-2*t)));
        return result;
    }
    void reset()throws IOException{
        if(images!=null)images.close();if(flow!=null)flow.close();
        if(a!=null)a.recycle();if(b!=null)b.recycle();a=b=null;
    }
    public void close()throws IOException{reset();result.recycle();}
}
