package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.os.*;
import android.net.*;
import android.graphics.*;
import java.io.*;
public class Check620 extends Instrumentation{
 public void onCreate(Bundle options){start();}
 public void onStart(){
 Bundle result=new Bundle();
 try{
 Context ctx=getTargetContext();
 Main a=(Main)startActivitySync(new Intent(ctx,Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
 File dir=ctx.getExternalFilesDir(null);
 float speed=(8+a.rate.getProgress())/10f;
 if(speed!=1.2f)throw new AssertionError(speed);
 result.putString("speed",String.valueOf(speed));
 File wave=new File(dir,"speed12.wav");
 try(InputStream in=getContext().getAssets().open("speed12.wav");FileOutputStream out=new FileOutputStream(wave)){byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);}
 Bitmap shoe;try(InputStream stream=getContext().getAssets().open("shoe.png")){shoe=BitmapFactory.decodeStream(stream);}
 String words="想给日常穿搭加点颜色？看看这双红色帆布鞋。搭配浅色牛仔裤，清爽又亮眼。换成一条白裙子，也能穿出不一样的感觉。再看鞋面，红色鞋带和鞋身相互呼应。喜欢这款配色的朋友，点开商品链接，看看有没有适合你的尺码吧。";
 VoiceAudio voice=Render.read(ctx,Uri.fromFile(wave));
 if(a.selectedFps!=30)throw new AssertionError("default fps");
 for(int i=0;i<3;i++){
   final int option=i;
   runOnMainSync(()->a.rates[option].performClick());
   int fps=a.selectedFps;
   if(fps!=new int[]{25,30,50}[i])throw new AssertionError("selector");
   int id=Product.MIX[0];String key="shoe"+fps;
   long start=SystemClock.elapsedRealtime();
   Product presenter=new Product(ctx,shoe,"红色帆布鞋",id,words);
   Render.run(ctx,voice,1,new File(dir,key+".mp4"),presenter,words,fps,(f,n)->{if(f%150==0)android.util.Log.i("Check620",key+" "+f+"/"+n);});
   StringBuilder plan=new StringBuilder();int last=-1;plan.append((SystemClock.elapsedRealtime()-start)+"ms ");
   for(int j=0;j<presenter.actions.length;j++){int x=presenter.actions[j];if(x!=last){plan.append(j+"="+x+" ");last=x;}}
   result.putString(key,plan.toString());android.util.Log.i("Check620",key+" "+plan);
 }
 finish(-1,result);
 }catch(Throwable err){result.putString("error",android.util.Log.getStackTraceString(err));finish(0,result);}
 }
}
