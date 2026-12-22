package cn.feather.pocket;
import android.content.Context;
import android.graphics.*;
import android.view.*;

final class BoxView extends View {
    final Bitmap image;
    final RectF box=new RectF(),display=new RectF();
    final Paint p=new Paint(3);
    float scale,px,py;
    int mode;
    BoxView(Context ctx,Bitmap b,Rect selection){
        super(ctx);image=b;box.set(selection);
        setContentDescription("拖动框内移动，拖动角点调整，框外拖动重新框选");
    }
    protected void onDraw(Canvas c){
        int w=image.getWidth(),h=image.getHeight();
        scale=Math.min((float)getWidth()/w,(float)getHeight()/h);
        float dx=(getWidth()-scale*w)/2,dy=(getHeight()-scale*h)/2;
        display.set(dx,dy,getWidth()-dx,getHeight()-dy);
        c.drawColor(0xff172624);p.setStyle(Paint.Style.FILL);p.setColor(Color.WHITE);
        c.drawBitmap(image,null,display,p);
        c.save();c.translate(dx,dy);c.scale(scale,scale);
        c.save();c.clipOutRect(box);c.drawColor(0x99000000);c.restore();
        p.setColor(0xff39efbf);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(4/scale);c.drawRect(box,p);
        p.setStyle(Paint.Style.FILL);
        for(float x:new float[]{box.left,box.right})for(float y:new float[]{box.top,box.bottom})
            c.drawCircle(x,y,10/scale,p);
        c.restore();
    }
    static float bound(float x,float lo,float hi){return Math.max(lo,Math.min(x,hi));}
    public boolean onTouchEvent(MotionEvent e){
        if(scale<=0)return false;
        float w=image.getWidth(),h=image.getHeight(),min=Math.min(36/scale,Math.min(w,h)/5);
        float x=bound((e.getX()-display.left)/scale,0,w),y=bound((e.getY()-display.top)/scale,0,h);
        switch(e.getActionMasked()){
            case MotionEvent.ACTION_DOWN:
                getParent().requestDisallowInterceptTouchEvent(true);px=x;py=y;
                float d=24*getResources().getDisplayMetrics().density/scale;
                int a=Math.min(Math.abs(x-box.left),Math.abs(x-box.right))<d?(x<box.centerX()?1:2):0;
                int b=Math.min(Math.abs(y-box.top),Math.abs(y-box.bottom))<d?(y<box.centerY()?4:8):0;
                mode=a*b!=0?a|b:box.contains(x,y)?16:32;break;
            case MotionEvent.ACTION_MOVE:
                if(mode==16){
                    box.offset(bound(x-px,-box.left,w-box.right),bound(y-py,-box.top,h-box.bottom));px=x;py=y;
                }else if(mode==32){
                    if(Math.abs(x-px)>=min&&Math.abs(y-py)>=min)box.set(Math.min(px,x),Math.min(py,y),Math.max(px,x),Math.max(py,y));
                }else{
                    if((mode&1)!=0)box.left=Math.min(x,box.right-min);
                    if((mode&2)!=0)box.right=Math.max(x,box.left+min);
                    if((mode&4)!=0)box.top=Math.min(y,box.bottom-min);
                    if((mode&8)!=0)box.bottom=Math.max(y,box.top+min);
                }
                invalidate();break;
            default:getParent().requestDisallowInterceptTouchEvent(false);
        }
        return true;
    }
}
