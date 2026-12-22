package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.os.*;
import android.net.*;
import android.graphics.*;
import java.io.*;
public class Check621 extends Instrumentation {
 int only=-1;
 public void onCreate(Bundle options){if(options!=null)only=Integer.parseInt(options.getString("only","-1"));start();}
 public void onStart(){
 Bundle result=new Bundle();
 try{
 Context ctx=getTargetContext();
 Main a=(Main)startActivitySync(new Intent(ctx,Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
 File dir=ctx.getExternalFilesDir(null);
 runOnMainSync(()->a.rates[2].performClick());
 if(a.selectedFps!=50||!a.smart.isChecked())throw new AssertionError("settings");
 String[] names={"红色帆布鞋","蓝牙耳机","户外折叠椅","太阳能投光灯","薄荷绿牙刷"};
 String[] files={"shoe.png","Shop.png","product0.png","product1.png","Toothbrush.png"};
 String[] ids={"shoe","earbuds","chair","solar","brush"};
 String[] scripts={
 "想给日常穿搭加点颜色？看看这双红色帆布鞋。搭配浅色牛仔裤，清爽又亮眼。换成一条白裙子，也能穿出不一样的感觉。再看鞋面，红色鞋带和鞋身相互呼应。喜欢这款配色的朋友，点开商品链接，看看有没有适合你的尺码吧。",
 "通勤路上想听首歌？看看这副白色蓝牙耳机。打开充电盒，左右两只一目了然。拉近看看耳塞的形状。喜欢入耳式的朋友，选购时记得确认手机是否兼容。",
 "周末去露营，想找个地方坐下来喝杯咖啡？看看这把黑色折叠椅。往下看，交叉支架撑起了椅面。收起来就能带走。下单前记得看看座宽和收纳尺寸。",
 "家里有个小院子，晚上想给门口添盏灯？看看这款太阳能投光灯。拉近看灯面，旁边还配有太阳能板。选购前先看看安装位置能不能晒到太阳。",
 "想给洗漱台添点清新的颜色？看看这把薄荷绿牙刷。手柄中间有一段椭圆形的纹路。再看刷头，绿色和白色刷毛交错排列。喜欢这个配色，点开看看吧。"};
 for(int i:new int[]{0,1,4,2,3}){
   if(only>=0&&i!=only||only==-2&&(i==2||i==3))continue;
   String id=ids[i];File wave=new File(dir,id+".wav");
   Bitmap raw;
   try(InputStream in=getContext().getAssets().open(files[i])){raw=BitmapFactory.decodeStream(in);}
   Bitmap cut=raw;
   if(i==1||i==4){
      final Bitmap input=raw;
      runOnMainSync(()->a.setPhoto(input));
      Thread worker=a.worker;if(worker!=null)worker.join();waitForIdleSync();
      cut=a.photo;if(cut==null)throw new IOException("cut "+id);
   }
   if(i==1&&cut.getHeight()<cut.getWidth()*.8f)throw new IOException("Incomplete earbud kit "+a.region+" "+cut.getWidth()+"x"+cut.getHeight());
   try(FileOutputStream out=new FileOutputStream(new File(dir,id+".png"))){cut.compress(Bitmap.CompressFormat.PNG,100,out);}
   if(i==0){
    try(InputStream in=getContext().getAssets().open("speed12.wav");FileOutputStream out=new FileOutputStream(wave)){byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);}
   }else if(!wave.isFile())Speech.synth(ctx,scripts[i],17,1.2f,wave);
   VoiceAudio voice=Render.read(ctx,Uri.fromFile(wave));
   Product p=new Product(ctx,cut,names[i],new int[]{6,20,19,21,23}[i],scripts[i]);
   long t=SystemClock.elapsedRealtime();
   Render.run(ctx,voice,1,new File(dir,id+".mp4"),p,scripts[i],a.selectedFps,(f,n)->{if(f%200==0)android.util.Log.i("Check621",id+" "+f+"/"+n);});
   StringBuilder plan=new StringBuilder();int last=-1;
   for(int j=0;j<p.actions.length;j++){int x=p.studio.hero(j)?99:p.actions[j];if(x!=last){plan.append(j+"="+x+" ");last=x;}}
   String data=(SystemClock.elapsedRealtime()-t)+"ms "+plan;
   result.putString(id,data);android.util.Log.i("Check621",id+" done "+data);
 }
 finish(-1,result);
 }catch(Throwable err){result.putString("error",android.util.Log.getStackTraceString(err));finish(0,result);}
 }
}
