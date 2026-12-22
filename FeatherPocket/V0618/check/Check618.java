package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.os.*;
import android.net.*;
import android.graphics.*;
import java.io.*;
public class Check618 extends Instrumentation{
 Bundle args;
 public void onCreate(Bundle options){args=options;start();}
 public void onStart(){
 Bundle result=new Bundle();
 try{
 Context ctx=getTargetContext();
 Main a=(Main)startActivitySync(new Intent(ctx,Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
 File dir=ctx.getExternalFilesDir(null);
 if(args.containsKey("mixes")){
  Bitmap shoe;try(InputStream stream=getContext().getAssets().open("shoe.png")){shoe=BitmapFactory.decodeStream(stream);}
  String words="想给日常穿搭加点颜色？看看这双红色帆布鞋。搭配浅色牛仔裤，清爽又亮眼。喜欢这款配色的朋友，点开商品链接，看看有没有适合你的尺码吧。";
  File wave=new File(dir,"voice.wav");Speech.synth(ctx,words,17,1.4f,wave);
  VoiceAudio voice=Render.read(ctx,Uri.fromFile(wave));short[] pcm=voice.convert(16000);
  for(int id=0;id<Product.NAMES.length;id++){
   for(boolean with:new boolean[]{false,true}){
    Product p=new Product(ctx,with?shoe:null,"",id,"");
    short[] samples=new short[480000];
    for(int n=25;n<=750;n++){
     p.plan(n,samples);int last=-1,count=0;
     for(int x:p.actions){
      if(!with&&x==6)throw new AssertionError("detail "+id);
      if(x!=last){last=x;count=0;}count++;
      if(x==6)continue;
      if(x<0||x>18||Product.mixIndex(id)>=0&&count>Product.safeFrames(x))throw new AssertionError(id+" "+n+" "+x);
     }
    }
   }
  }
  result.putString("plans","34848 ok");
  Product test=new Product(ctx,null,"",6,"");
  try(Host host=new Host(ctx.getAssets(),pcm,test)){
    for(int j=0;j<19;j++)if(j!=6){
     java.util.Arrays.fill(test.actions,j);
     host.draw(0);if(!host.guide.ready)throw new AssertionError("guide "+j);
    }
  }
  result.putString("poses","18 ok");
  for(int i=0;i<=6;i++){
   int id=Product.MIX[i%6];String key="mix"+i;
   Product p=new Product(ctx,i==6?null:shoe,i==6?"":"红色帆布鞋",id,words);
   Render.run(ctx,voice,1,new File(dir,key+".mp4"),p,words,(f,n)->{});
   StringBuilder plan=new StringBuilder();int last=-1;
   for(int j=0;j<p.actions.length;j++){int x=p.actions[j];if(x!=last){plan.append(j+"="+(x==6?"特写":Product.NAMES[x])+" ");last=x;}}
   result.putString(key,plan.toString());android.util.Log.i("Check618",key+" "+plan);
  }
  finish(-1,result);return;
 }
 if(args.containsKey("english")){
  for(String noun:new String[]{"Canvas Shoes","Food Steamer","Power Strip","3x3 Speed Cube","Electric Kettle"}){
   Bitmap image=Bitmap.createBitmap(900,1900,Bitmap.Config.ARGB_8888);
   Canvas canvas=new Canvas(image);canvas.drawColor(Color.WHITE);
   Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);paint.setTextSize(36);paint.setColor(Color.BLACK);
   int y=980;
   for(String line:new String[]{"Variations Available","Free Shipping","After Voucher",noun+" for daily use","Product details","Chat Now","Add to Cart"}){
    canvas.drawText(line,45,y,paint);y+=94;
   }
   Shop scan=new Shop();scan.scan(ctx,image);
   result.putString(noun,scan.product()+" / "+scan.excerpt());image.recycle();
  }
  finish(-1,result);return;
 }
 if(args.containsKey("turn")){
 Product p=new Product(ctx,BitmapFactory.decodeFile(new File(dir,"P3.png").getPath()),"插线板",1,"");
 short[] pcm=Render.read(ctx,Uri.fromFile(new File(dir,"P3.wav"))).convert(16000);
 java.util.Arrays.fill(pcm,48000,64000,(short)0);
 try(Host h=new Host(ctx.getAssets(),pcm,p);PrintWriter log=new PrintWriter(new File(dir,"turn.csv"))){
 java.util.Arrays.fill(p.actions,1);
 for(int i=0;i<150;i++){
 int[] px=h.draw(i);log.println(i+","+h.turn+","+h.guide.rest[i]+","+h.guide.ready);
 if(i%10==0||i==76||i==99)try(FileOutputStream out=new FileOutputStream(new File(dir,"T"+i+".jpg"))){
 Bitmap b=Bitmap.createBitmap(px,h.W,h.H,Bitmap.Config.ARGB_8888);b.compress(Bitmap.CompressFormat.JPEG,96,out);b.recycle();}
 }}
 finish(-1,result);return;
 }
 String[] names={"帆布鞋","蒸锅","插线板","三阶魔方","电热水壶"};
 String[] words={"想给日常穿搭加点颜色？看看这双红色帆布鞋。搭配浅色牛仔裤，清爽又亮眼。","早餐想同时蒸包子和玉米？看看这款多层蒸锅。上下分层，摆放食材更方便。","桌上充电线多了？看看这款插线板。插孔和充电接口排在一起，选购前记得核对规格。","想给自己找个小挑战？试试这款三阶魔方。先拼好一面，再慢慢练习整层还原。","喜欢在家泡茶的朋友，看看这款黑色电热水壶。弧形手柄，搭配银色壶嘴，简洁又耐看。"};
 for(int i=0;i<5;i++){
  String k="P"+(i+1);if(args.containsKey("only")&&!args.getString("only").contains(""+(i+1)))continue;
  File file=new File(dir,k+".jpg");
  try(InputStream in=getContext().getAssets().open((i+1)+".jpg");FileOutputStream out=new FileOutputStream(file)){byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);}
  runOnMainSync(()->a.onActivityResult(2,-1,new Intent().setData(Uri.fromFile(file))));
  Thread t=a.worker;if(t!=null)t.join();waitForIdleSync();
  String report=k+" "+a.title.getText()+" "+a.region+" "+a.shop.engine+" "+a.shop.note+" "+a.shop.excerpt()+" / "+String.join(" | ",a.shop.titles);
  result.putString(k,report);android.util.Log.i("Check618",report);
  try(FileOutputStream out=new FileOutputStream(new File(dir,k+".png"))){a.photo.compress(Bitmap.CompressFormat.PNG,100,out);}
  try(FileOutputStream out=new FileOutputStream(new File(dir,k+".txt"))){out.write((report+"\n"+words[i]).getBytes("UTF-8"));}
  if(args.containsKey("ui")){runOnMainSync(()->{a.script.setText(words[0]);a.scroll.scrollTo(0,0);});SystemClock.sleep(180000);break;}if(args.containsKey("images"))continue;
  Product product=new Product(ctx,a.photo,a.title.getText().toString(),6,words[i]);File wav=new File(dir,k+".wav");
  Speech.synth(ctx,words[i],17,1.4f,wav);
  Render.run(ctx,Render.read(ctx,Uri.fromFile(wav)),1,new File(dir,k+".mp4"),product,words[i],(f,n)->{if(f%50==0)android.util.Log.i("Check618",k+" "+f+"/"+n);});
 }
 finish(-1,result);
 }catch(Throwable err){result.putString("error",android.util.Log.getStackTraceString(err));finish(0,result);}
 }
}






