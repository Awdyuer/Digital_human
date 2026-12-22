package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.os.*;
import android.graphics.*;
import java.io.*;

public class Check625 extends Instrumentation {
 public void onCreate(Bundle options){start();}
 public void onStart(){
   Bundle result=new Bundle();
   try{
    Context ctx=getTargetContext();
    Main a=(Main)startActivitySync(new Intent(ctx,Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    File dir=new File(ctx.getExternalFilesDir(null),"language");dir.mkdirs();
    runOnMainSync(()->{a.rates[2].performClick();a.clearVoice.performClick();a.sol.performClick();});
    if(a.selectedFps!=50||a.voice!=17||a.englishVoice!=1)throw new AssertionError("selection");
    String en="Looking for a pair of wireless earbuds? Take a closer look at these white earbuds and their charging case. Check the details before you order.";
    String zh="通勤路上想听首歌？看看这副白色蓝牙耳机。打开充电盒，左右两只一目了然。";
    String both="大家好，今天来看看这款 AirPods Pro。\nTake a closer look at these white earbuds. The charging case fits in your pocket.\n喜欢这种入耳式设计，记得先确认手机是否兼容。";
    String[] scripts={en,en,zh,both,"Save 20 percent on 2 items. USB and LED. AirPods Pro 3."};
    String[] ids={"Maple","Sol","Chinese","Bilingual","numbers"};
    for(int i=0;i<scripts.length;i++){
      int j=i;runOnMainSync(()->{a.script.setText(scripts[j]);(j==1?a.sol:a.maple).performClick();(j==2?a.high:a.clearVoice).performClick();});
      File wav=new File(dir,ids[i]+".wav");
      double seconds=Speech.synth(ctx,scripts[i],a.voice,a.englishVoice,1.2f,wav);
      result.putString(ids[i],""+seconds);android.util.Log.i("Lang625",ids[i]+" "+seconds);
      if(seconds<2)throw new AssertionError("short");
    }
    Captions cap=new Captions(both);
    if(cap.lines.contains("pocket")||cap.lines.size()>12)throw new AssertionError("caption split");
    android.util.Log.i("Lang625",cap.lines.toString());
    Bitmap cut;
    try(InputStream in=getContext().getAssets().open("earbuds.png")){cut=BitmapFactory.decodeStream(in);}
    Product product=new Product(ctx,cut,"蓝牙耳机",20,both);
    VoiceAudio voice=Render.read(ctx,android.net.Uri.fromFile(new File(dir,"Bilingual.wav")));
    Render.run(ctx,voice,1,new File(dir,"Bilingual.mp4"),product,both,50,(f,n)->{if(f%200==0)android.util.Log.i("Lang625","frames "+f+"/"+n);});
    finish(-1,result);
   }catch(Throwable err){result.putString("error",android.util.Log.getStackTraceString(err));finish(0,result);}
 }
}
