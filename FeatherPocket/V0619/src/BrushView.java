package cn.feather.pocket;

import android.content.Context;
import android.graphics.*;
import android.view.*;

final class BrushView extends View {
    final Bitmap image,marks;
    final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
    final Canvas mask;
    final RectF frame=new RectF();
    float scale,x,y;
    BrushView(Context ctx,Bitmap src){
        super(ctx);image=src;
        marks=Bitmap.createBitmap(src.getWidth(),src.getHeight(),Bitmap.Config.ALPHA_8);
        mask=new Canvas(marks);
        pen.setColor(0xffff5039);pen.setStrokeCap(Paint.Cap.ROUND);
        setContentDescription("拖动涂抹要修复的图标");
    }
    protected void onDraw(Canvas c){
        scale=Math.min(getWidth()/(float)image.getWidth(),getHeight()/(float)image.getHeight());
        float l=(getWidth()-scale*image.getWidth())/2,t=(getHeight()-scale*image.getHeight())/2;
        frame.set(l,t,getWidth()-l,getHeight()-t);
        c.drawColor(0xffbbcbd4);c.drawBitmap(image,null,frame,new Paint(Paint.FILTER_BITMAP_FLAG));
        Paint overlay=new Paint();overlay.setColor(0xafff5039);c.drawBitmap(marks,null,frame,overlay);
    }
    public boolean onTouchEvent(MotionEvent e){
        if(scale<=0)return false;
        float i=(e.getX()-frame.left)/scale,j=(e.getY()-frame.top)/scale;
        switch(e.getActionMasked()){
            case MotionEvent.ACTION_DOWN:
                getParent().requestDisallowInterceptTouchEvent(true);
                pen.setStrokeWidth(14*getResources().getDisplayMetrics().density/scale);
                mask.drawPoint(i,j,pen);break;
            case MotionEvent.ACTION_MOVE:case MotionEvent.ACTION_UP:mask.drawLine(x,y,i,j,pen);break;
            default:return true;
        }
        x=i;y=j;invalidate();return true;
    }
    String method="LaMa 修复";
    Bitmap repair()throws Exception{
        int w=image.getWidth(),h=image.getHeight(),n=w*h;
        int[] pixels=new int[n];boolean[] marked=new boolean[n];
        marks.getPixels(pixels,0,w,0,0,w,h);
        for(int k=0;k<n;k++)marked[k]=(pixels[k]>>>24)>60;
        image.getPixels(pixels,0,w,0,0,w,h);
        int count=0,area=0;
        for(int k=0;k<n;k++){
            if((pixels[k]>>>24)>=65){area++;if(marked[k])count++;}
        }
        if(count==0)throw new java.io.IOException("请在商品上涂抹需要补纹的部分");
        if(count>area*.30)throw new java.io.IOException("涂抹范围过大，请缩小范围或换图");
        try{return Lama.restore(getContext(),image,null,0,0,marked);}
        catch(InterruptedException e){throw e;}
        catch(Exception|LinkageError|OutOfMemoryError e){
            if(count>area*.12)throw new java.io.IOException("模型暂不可用，请缩小修复范围");
            method="基础补纹";
            for(int k=0;k<n;k++)if((pixels[k]>>>24)<65)marked[k]=false;
        }
        Bitmap result=Repair.fill(pixels,marked,w,h);
        if(result==null)throw new java.io.IOException("没有可借用的周围纹理");
        return result;
    }
}
