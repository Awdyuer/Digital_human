package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.os.*;
import android.net.*;
import android.graphics.*;
import java.io.*;
public class Check619 extends Instrumentation{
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
 File wave=new File(dir,"source.wav");
 try(InputStream in=getContext().getAssets().open("source.wav");FileOutputStream out=new FileOutputStream(wave)){byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);}
 VoiceAudio src=Render.read(ctx,Uri.fromFile(wave));
 short[] pcm=src.convert(16000);
 Product p=new Product(ctx,null,"",6,"");
 try(Host h=new Host(ctx.getAssets(),pcm,p)){
  if(p.actions.length!=299)throw new AssertionError(p.actions.length);
  java.util.Arrays.fill(p.actions,0,84,9);java.util.Arrays.fill(p.actions,84,172,14);
  java.util.Arrays.fill(p.actions,172,214,6);java.util.Arrays.fill(p.actions,214,299,16);
  try(DataOutputStream f=new DataOutputStream(new BufferedOutputStream(new FileOutputStream(new File(dir,"fixed.bin"))))){
   for(int i=0;i<299;i++){
    int[] px=h.draw(i);if(p.actions[i]==6)continue;
    Bitmap b=Bitmap.createBitmap(px,720*90+135,720,450,560,Bitmap.Config.ARGB_8888);
    ByteArrayOutputStream mem=new ByteArrayOutputStream();b.compress(Bitmap.CompressFormat.JPEG,98,mem);b.recycle();
    f.writeInt(i);f.writeInt(mem.size());mem.writeTo(f);
   }
  }
 }
 android.util.Log.i("Check619","original audio done");
 Bitmap shoe;try(InputStream stream=getContext().getAssets().open("shoe.png")){shoe=BitmapFactory.decodeStream(stream);}
 String words="想给日常穿搭加点颜色？看看这双红色帆布鞋。搭配浅色牛仔裤，清爽又亮眼。换成一条白裙子，也能穿出不一样的感觉。再看鞋面，红色鞋带和鞋身相互呼应。喜欢这款配色的朋友，点开商品链接，看看有没有适合你的尺码吧。";
 File voiceFile=new File(dir,"speed12.wav");Speech.synth(ctx,words,17,speed,voiceFile);
 VoiceAudio voice=Render.read(ctx,Uri.fromFile(voiceFile));
 short[] signal=voice.convert(16000);
 if(signal.length<352000)voice=new VoiceAudio(java.util.Arrays.copyOf(signal,354000),16000);
 for(int i=0;i<6;i++){
   int id=Product.MIX[i];String key="mix"+i;
   Product presenter=new Product(ctx,shoe,"红色帆布鞋",id,words);
   Render.run(ctx,voice,1,new File(dir,key+".mp4"),presenter,words,(f,n)->{});
   StringBuilder plan=new StringBuilder();int last=-1;
   for(int j=0;j<presenter.actions.length;j++){int x=presenter.actions[j];if(x!=last){plan.append(j+"="+x+" ");last=x;}}
   result.putString(key,plan.toString());android.util.Log.i("Check619",key+" "+plan);
 }
 finish(-1,result);
 }catch(Throwable err){result.putString("error",android.util.Log.getStackTraceString(err));finish(0,result);}
 }
}
