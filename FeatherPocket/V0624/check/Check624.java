package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.os.*;
import android.graphics.*;
import java.io.*;
public class Check624 extends Instrumentation {
 boolean render;
 public void onCreate(Bundle options){render=options!=null&&"yes".equals(options.getString("render"));start();}
 public void onStart(){
 Bundle result=new Bundle();
 try{
 Context ctx=getTargetContext();
 Main a=(Main)startActivitySync(new Intent(ctx,Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
 File dir=new File(ctx.getExternalFilesDir(null),"cuts");dir.mkdirs();
 runOnMainSync(()->a.rates[2].performClick());
 if(a.selectedFps!=50)throw new AssertionError("50fps");
 for(String file:new String[]{"shoe.jpg","solar.jpg","chair.jpg","brush.png","earbuds.png"}){
  String id=file.split("\\.")[0];Bitmap src;
  File original=new File(ctx.getCacheDir(),file);
  try(InputStream in=getContext().getAssets().open(file);FileOutputStream out=new FileOutputStream(original)){
    byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);
  }
  src=Product.load(ctx,android.net.Uri.fromFile(original));
  long start=SystemClock.elapsedRealtime();
  runOnMainSync(()->{
      try{Main.class.getDeclaredMethod("setPhoto",Bitmap.class,android.net.Uri.class).invoke(a,src,android.net.Uri.fromFile(original));}
      catch(NoSuchMethodException e){a.setPhoto(src);}
      catch(Exception e){throw new RuntimeException(e);}
  });
  Thread worker=a.worker;if(worker!=null)worker.join();waitForIdleSync();
  Bitmap cut=a.photo;
  if(cut==null||cut==src)throw new AssertionError(id);
  String info=a.title.getText()+" "+a.region+" "+a.shop.engine+" "+a.shop.note+" "+a.shop.overlays.report+" "+cut.getWidth()+"x"+cut.getHeight()+" "+(SystemClock.elapsedRealtime()-start)+"ms";
  result.putString(id,info.replace("\n"," "));android.util.Log.i("Cut624",id+" "+info);
  try(FileOutputStream out=new FileOutputStream(new File(dir,id+".png"))){cut.compress(Bitmap.CompressFormat.PNG,100,out);}
 }
 if(render){
    String script="通勤路上想听首歌？看看这副白色蓝牙耳机。打开充电盒，左右两只一目了然。拉近看看耳塞的形状。喜欢入耳式的朋友，选购时记得确认手机是否兼容。";
    File voice=new File(ctx.getCacheDir(),"earbuds.wav");
    try(InputStream in=getContext().getAssets().open("earbuds.wav");FileOutputStream out=new FileOutputStream(voice)){
       byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);
    }
    Product p=new Product(ctx,a.photo,a.title.getText().toString(),20,script);
    Render.run(ctx,Render.read(ctx,android.net.Uri.fromFile(voice)),1,new File(dir,"earbuds.mp4"),p,script,a.selectedFps,(f,n)->{});
 }
 finish(-1,result);
 }catch(Throwable e){result.putString("error",android.util.Log.getStackTraceString(e));finish(0,result);}
 }
}
