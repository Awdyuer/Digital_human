package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.os.*;
import android.net.*;
import android.graphics.*;
import java.io.*;
public class Probe extends Instrumentation{
    Bundle args;
    static void checkContours(Bitmap pic,int n,Bundle result){
        if(n==0){
            int supported=0;
            for(int y=315;y<=370;y++){
                int x=60+(y-315)*9/55;
                for(int j=x-3;j<=x+3;j++)if(Color.alpha(pic.getPixel(j,y))>=160){supported++;break;}
            }
            result.putInt("thinRows",supported);
            if(supported<55)throw new AssertionError("lost thin leg");
            int[] raw=new int[48*48],mask=new int[48*48];
            java.util.Arrays.fill(raw,Color.WHITE);
            for(int y=5;y<42;y++){
                int k=y*48+y;
                mask[k]=raw[k]=Color.BLACK;
                mask[k+4]=raw[k+4]=Color.BLACK;
            }
            mask[20*48+20]=0;
            Contours.refine(mask,raw,48,48,0,0,47,47,true,true,false);
            if(mask[20*48+20]!=Color.BLACK||mask[20*48+22]!=0)throw new AssertionError("diagonal gap");
        }
        if(n==1&&(Color.alpha(pic.getPixel(135,50))<150||Color.alpha(pic.getPixel(132,222))<150))
            throw new AssertionError("missing panel or housing");
        if(n==2){
            int clear=0;
            for(int y=300;y<355;y++)for(int x=380;x<490;x++)if(Color.alpha(pic.getPixel(x,y))<20)clear++;
            result.putInt("armClear",clear);
            int floor=0;
            for(int y=667;y<680;y++)for(int x=201;x<236;x++)if(Color.alpha(pic.getPixel(x,y))<20)floor++;
            result.putInt("floorClear",floor);
            if(floor<435)throw new AssertionError("floor spill");
            if(clear<6000||Color.alpha(pic.getPixel(545,314))<135||
                Color.alpha(pic.getPixel(300,470))<150||Color.alpha(pic.getPixel(320,762))<80)
                throw new AssertionError("arm or support");
        }
    }
    public void onCreate(Bundle options){args=options;start();}
    public void onStart(){
        Bundle result=new Bundle();
        try{
            Context ctx=getTargetContext();
            Main a=(Main)startActivitySync(new Intent(ctx,Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            if(args.containsKey("lip611")){
                File dir=ctx.getExternalFilesDir(null);
                if(a.rate.getProgress()!=6||a.rate.getMax()!=8)throw new AssertionError("speed");
                String script="喜欢运动穿搭的朋友，推荐你看看这双红色运动鞋。白T恤配牛仔裤，脚下这一抹红就很出彩。点开下方链接，按脚长对照尺码表，合适就下单吧！";
                android.media.MediaMetadataRetriever retriever=new android.media.MediaMetadataRetriever();
                retriever.setDataSource(new File(dir,"reference611.mp4").getPath());
                Bitmap still=retriever.getFrameAtTime(5400000,android.media.MediaMetadataRetriever.OPTION_CLOSEST);
                retriever.release();
                Bitmap shoes=Bitmap.createBitmap(still,60,410,600,336).copy(Bitmap.Config.ARGB_8888,true);
                for(int y=0;y<shoes.getHeight();y++)for(int x=0;x<shoes.getWidth();x++){
                    int c=shoes.getPixel(x,y),red=Color.red(c)-Color.green(c);
                    int alpha=Math.min(255,Math.max(0,Math.max((red-5)*10,(154-Color.green(c))*12)));
                    shoes.setPixel(x,y,Color.argb(alpha,Color.red(c),Color.green(c),Color.blue(c)));
                }
                try(FileOutputStream out=new FileOutputStream(new File(dir,"red.png"))){shoes.compress(Bitmap.CompressFormat.PNG,100,out);}
                Product product=new Product(ctx,shoes,"运动鞋",6,script);
                for(int motion=0;motion<7;motion++){
                        Product check=new Product(ctx,shoes,"运动鞋",motion,"");
                    for(int total=25;total<=750;total++){
                        check.plan(total,new short[0]);
                        int last=-1,age=0;
                        for(int action:check.actions){
                            if(last!=action)age=0;last=action;
                            if(++age>Product.safeFrames(action))throw new AssertionError("unsafe "+action+" "+total+" "+age);
                        }
                    }
                }
                result.putString("plan","OK");
                File wav=new File(dir,"new611.wav");
                double seconds=Speech.synth(ctx,script,17,(8+a.rate.getProgress())/10f,wav);
                result.putDouble("duration",seconds);
                VoiceAudio voice=Render.read(ctx,Uri.fromFile(wav));
                File movie=new File(dir,"red611.mp4");
                Render.run(ctx,voice,1,movie,product,script,(frame,total)->{
                    if(frame%100==0)android.util.Log.i("Pocket","red611 "+frame+"/"+total);
                });
                StringBuilder cuts=new StringBuilder();int prev=-1;
                for(int i=0;i<product.actions.length;i++){
                    if(prev!=product.actions[i])cuts.append(i+":"+product.actions[i]+" ");
                    prev=product.actions[i];
                }
                result.putString("cuts",cuts.toString());
                result.putLong("bytes",movie.length());
                finish(-1,result);return;
            }
            if(args.containsKey("brand")){
                String label=ctx.getApplicationInfo().loadLabel(ctx.getPackageManager()).toString();
                if(!"带货精灵".equals(label))throw new AssertionError(label);
                android.graphics.drawable.Drawable mark=ctx.getApplicationInfo().loadIcon(ctx.getPackageManager());
                if(!(mark instanceof android.graphics.drawable.AdaptiveIconDrawable))throw new AssertionError("adaptive icon");
                File dir=ctx.getExternalFilesDir(null);
                for(int size:new int[]{256,1024}){
                    Bitmap icon=Bitmap.createBitmap(size,size,Bitmap.Config.ARGB_8888);
                    mark.setBounds(0,0,size,size);
                    mark.draw(new Canvas(icon));
                    try(FileOutputStream out=new FileOutputStream(new File(dir,"brand"+size+".png"))){
                        icon.compress(Bitmap.CompressFormat.PNG,100,out);
                    }
                }
                waitForIdleSync();SystemClock.sleep(700);
                try(FileOutputStream out=new FileOutputStream(new File(dir,"home610.png"))){
                    getUiAutomation().takeScreenshot().compress(Bitmap.CompressFormat.PNG,100,out);
                }
                result.putString("brand",label);
                finish(-1,result);return;
            }
            if(args.containsKey("audio69")){
                File dir=ctx.getExternalFilesDir(null),source=new File(dir,"shoes.wav");
                VoiceAudio wav=Render.read(ctx,Uri.fromFile(source));
                if(wav.rate!=24000||wav.samples.length!=625197)throw new AssertionError("source "+wav.rate+" "+wav.samples.length);
                runOnMainSync(()->{a.mode(false,11);a.uri=Uri.fromFile(source);});
                for(int i=0;i<3;i++){
                    final int m=i;
                    runOnMainSync(()->{a.tones[m].performClick();a.preview.performClick();});
                    Thread task=a.worker;if(task!=null)task.join();
                    waitForIdleSync();
                    VoiceAudio played=Render.read(ctx,Uri.fromFile(a.monitor));
                    if(a.tone!=i||played.rate!=24000||!java.util.Arrays.equals(played.samples,wav.master(i).samples))throw new AssertionError("audition "+i);
                    if(i==0&&!java.util.Arrays.equals(played.samples,wav.samples))throw new AssertionError("original");
                    played.save(new File(dir,"mode"+i+".wav"));
                    runOnMainSync(()->a.stopSound());
                    result.putInt("preview"+i,played.samples.length);
                }
                runOnMainSync(()->{a.mode(true,11);a.tones[1].performClick();a.scroll.fullScroll(android.view.View.FOCUS_DOWN);});
                SystemClock.sleep(450);
                try(FileOutputStream out=new FileOutputStream(new File(dir,"sound.png"))){
                    getUiAutomation().takeScreenshot().compress(Bitmap.CompressFormat.PNG,100,out);
                }
                String text=new String(Host.asset(getContext().getAssets(),"shoes69.txt"),"UTF-8").trim();
                File movie=new File(dir,"Shoes-soft.mp4");
                long start=SystemClock.elapsedRealtime();
                Render.run(ctx,wav,a.tone,movie,null,text,(f,total)->{
                    if(f%100==0)android.util.Log.i("Pocket","Shoes "+f+"/"+total);
                });
                result.putLong("renderMs",SystemClock.elapsedRealtime()-start);
                result.putLong("bytes",movie.length());
                finish(-1,result);return;
            }
            if(args.containsKey("semantic")){
                runOnMainSync(()->{
                    a.details.setVisibility(android.view.View.VISIBLE);
                    a.title.setText("运动鞋爱好者");a.facts.setText("画面里最显眼的是红色");
                    a.length.setSelection(2);a.organize.performClick();
                });
                waitForIdleSync();
                if(!a.title.getText().toString().equals("运动鞋")||!a.audience.getText().toString().equals("运动鞋爱好者")||!"红色".contentEquals(a.facts.getText()))throw new AssertionError("split");
                runOnMainSync(()->a.scroll.scrollTo(0,a.details.getTop()+a.title.getTop()-95));
                SystemClock.sleep(450);
                try(FileOutputStream out=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"fields.png"))){
                    getUiAutomation().takeScreenshot().compress(Bitmap.CompressFormat.PNG,100,out);
                }
                Offer o=a.offer();
                String text=Styles.local(ctx,0,o,2);
                StringBuilder examples=new StringBuilder("# 红色运动鞋 · 离线带货稿\n\n");
                for(int i=0;i<8;i++){
                    examples.append("## ").append(Styles.names[i]).append("\n\n");
                    for(int j=0;j<3;j++){
                        String line=Styles.local(ctx,i,o,j);
                        if(line.contains("这款运动鞋爱好者")||!line.contains("红色运动鞋")||!line.contains("点"))throw new AssertionError(line);
                        examples.append("**约 ").append(new int[]{15,20,30}[j]).append(" 秒**  ").append(line).append("\n\n");
                    }
                }
                try(FileOutputStream out=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"shoes.md"))){
                    out.write(examples.toString().getBytes("UTF-8"));
                }
                runOnMainSync(()->a.draft.performClick());
                Thread thread=a.worker;if(thread!=null)thread.join();
                waitForIdleSync();SystemClock.sleep(600);
                try(FileOutputStream out=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"sales.png"))){
                    getUiAutomation().takeScreenshot().compress(Bitmap.CompressFormat.PNG,100,out);
                }
                android.view.accessibility.AccessibilityNodeInfo root=getUiAutomation().getRootInActiveWindow();
                if(root.findAccessibilityNodeInfosByText("是，采用").isEmpty())throw new AssertionError("button");
                root.findAccessibilityNodeInfosByText("是，采用").get(0).performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK);
                SystemClock.sleep(500);waitForIdleSync();
                if(!text.contentEquals(a.script.getText()))throw new AssertionError("adoption "+a.script.getText());
                result.putString("text",text);
                double seconds=Speech.synth(ctx,text,11,1.1f,new File(ctx.getExternalFilesDir(null),"shoes.wav"));
                result.putString("voice",Double.toString(seconds));
                runOnMainSync(()->{a.title.setText("跑步爱好者");a.draft.performClick();});
                if(a.title.getError()==null||a.worker!=null)throw new AssertionError("people only");
                if(!Shop.category("Red sneakers for students").equals("运动鞋"))throw new AssertionError("OCR sneakers");
                if(!Shop.category("Running shoes replacement insoles").equals("鞋垫"))throw new AssertionError("accessory");
                result.putString("semantics","PASS");finish(-1,result);return;
            }
            if(args.containsKey("draftUI")){
                String content="正在挑运动鞋爱好者的朋友，推荐你看看这款运动鞋爱好者。画面里最显眼的是红色。挑的时候，把最常用的场景想清楚，再看哪款更适合自己。有几款拿不定主意的话，可以先收藏起来对比。点开下方商品链接，对照详情页选好规格，合适就下单吧！";
                String before="这是采用之前的原稿。";
                AlertDialog[] dialog=new AlertDialog[1];
                runOnMainSync(()->{
                    a.details.setVisibility(android.view.View.VISIBLE);
                    a.title.setText("运动鞋爱好者");a.script.setText(before);
                    a.length.setSelection(2);a.page.requestFocus();
                    dialog[0]=a.reviewDraft(new DeepSeek.Reply("运动鞋",content,""),true,0,"品名：运动鞋爱好者 → 运动鞋");
                });
                waitForIdleSync();
                runOnMainSync(()->dialog[0].getButton(-2).performClick());
                waitForIdleSync();
                if(!before.contentEquals(a.script.getText())||!"运动鞋爱好者".contentEquals(a.title.getText()))throw new AssertionError("decline");
                runOnMainSync(()->dialog[0]=a.reviewDraft(new DeepSeek.Reply("运动鞋爱好者",content,""),false,0,""));
                waitForIdleSync();SystemClock.sleep(420);
                for(String state:new String[]{"preview","adopted"}){
                    try(FileOutputStream out=new FileOutputStream(new File(ctx.getExternalFilesDir(null),state+".png"))){
                        getUiAutomation().takeScreenshot().compress(Bitmap.CompressFormat.PNG,100,out);
                    }
                    if(state.equals("preview")){
                        runOnMainSync(()->dialog[0].getButton(-1).performClick());
                        waitForIdleSync();SystemClock.sleep(520);
                    }
                }
                if(!content.contentEquals(a.script.getText())||a.script.getSelectionEnd()!=0||a.script.getScrollY()!=0)
                    throw new AssertionError("content/selection");
                Rect visible=new Rect();
                if(!a.script.getLocalVisibleRect(visible)||visible.top>0||a.script.getLayout().getHeight()>a.script.getHeight())
                    throw new AssertionError("clipped "+visible);
                result.putString("local",a.scriptCount.getText()+" lines="+a.script.getLineCount()+" visible="+visible+" height="+a.script.getHeight());
                String multi="这里是第一句。\n"+content+"\n这里是最后一句。";
                runOnMainSync(()->dialog[0]=a.reviewDraft(new DeepSeek.Reply("运动鞋",multi,""),true,0,""));
                waitForIdleSync();runOnMainSync(()->dialog[0].getButton(-1).performClick());waitForIdleSync();
                if(!multi.contentEquals(a.script.getText())||!"运动鞋".contentEquals(a.title.getText()))throw new AssertionError("cloud");
                result.putString("cloud","multiline OK");
                finish(-1,result);return;
            }
            if(args.containsKey("shops")){
                org.json.JSONObject body=DeepSeek.request("OCR：Chair Cover",0);
                if(body.getInt("max_tokens")!=128||!"disabled".equals(body.getJSONObject("thinking").getString("type")))throw new AssertionError("token cap");
                org.json.JSONObject response=new org.json.JSONObject("{choices:[{finish_reason:'stop',message:{content:'椅套\\n选椅套时，记得先量一下椅面的宽度。'}}],usage:{total_tokens:123}}");
                DeepSeek.Reply reply=DeepSeek.parse(response);
                if(!reply.name.equals("椅套")||!reply.usage.contains("123"))throw new AssertionError("parse");
                response.getJSONArray("choices").getJSONObject(0).put("finish_reason","length");
                try{DeepSeek.parse(response);throw new AssertionError("truncated");}catch(IOException expected){}
                result.putString("mock","OK");
                StringBuilder drafts=new StringBuilder();
                int n=0;
                Bitmap grid=Bitmap.createBitmap(1080,400,Bitmap.Config.ARGB_8888);
                Canvas canvas=new Canvas(grid);
                canvas.drawColor(0xffbbccd6);
                Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
                paint.setTextSize(26);
                for(String file:new String[]{"f43ba339.jpg","f4b03859.jpg","4fcb3ea8.jpg","Shop.png","Toothbrush.png"}){
                    File image=new File(ctx.getCacheDir(),"testpage");
                    try(InputStream in=getContext().getAssets().open(file);FileOutputStream out=new FileOutputStream(image)){
                        byte[] buf=new byte[65536];int count;while((count=in.read(buf))>0)out.write(buf,0,count);
                    }
                    long started=SystemClock.elapsedRealtime();
                    runOnMainSync(()->a.onActivityResult(2,-1,new Intent().setData(Uri.fromFile(image))));
                    Thread task=a.worker;if(task!=null)task.join();waitForIdleSync();
                    String name=a.title.getText().toString();
                    result.putString("page"+n,(SystemClock.elapsedRealtime()-started)+"ms "+name+" "+a.shop.evidence+" "+a.shop.visual+" "+a.shop.note+" "+a.region+" "+a.shop.excerpt());
                    if(!name.replace(" ","").equalsIgnoreCase(new String[]{"折叠椅","太阳能灯","椅套","AirPodsPro3","牙刷"}[n]))throw new AssertionError(file);
                    if(n==3&&a.shop.excerpt().matches(".*(红包|券满).*"))throw new AssertionError("promo");
                    if(n<3&&(a.shop.excerpt().length()>96||a.shop.excerpt().contains("Voucher")||a.shop.region==null))throw new AssertionError("region/summary "+file);
                    Repair overlay=a.shop.overlays;
                    result.putString("repair"+n,"icons="+overlay.icons.size()+" windows="+overlay.windows+" "+overlay.report);
                    if(n<3){
                        Repair raw=Repair.find(a.sourcePage,a.region);
                        for(Repair.Icon ic:raw.icons)result.putString("coords"+n+ic.play,ic.x+","+ic.y+","+ic.r);
                        if(n==0){
                            Repair.Icon play=null;
                            for(Repair.Icon ic:raw.icons)if(ic.play)play=ic;
                            if(play==null||Math.abs(play.x-461)>8||Math.abs(play.y-239)>8)throw new AssertionError("play position");
                        }
                        raw.mapped=true;
                        if(n==0||n==2)raw.windows.clear();
                        long startModel=SystemClock.elapsedRealtime();
                        raw.enhance(ctx,a.original,a.original);
                        result.putString("raw"+n,raw.report+" "+(SystemClock.elapsedRealtime()-startModel)+"ms");
                        if(raw.passes!=1||raw.fixed==null)throw new AssertionError("LaMa unavailable "+n);
                        if(n==0&&Focus.high(raw.fixed.getPixel(461,239))>120)throw new AssertionError("play center still bright");
                        Rect detail=n==0?new Rect(300,85,620,405):n==1?new Rect(0,0,320,320):new Rect(0,0,240,240);
                        Bitmap compare=Bitmap.createBitmap(640,320,Bitmap.Config.ARGB_8888);
                        Canvas board=new Canvas(compare);
                        board.drawBitmap(a.original,detail,new Rect(0,0,320,320),null);
                        board.drawBitmap(raw.fixed,detail,new Rect(320,0,640,320),null);
                        try(FileOutputStream stream=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"detail"+n+".png"))){
                            compare.compress(Bitmap.CompressFormat.PNG,100,stream);
                        }
                        if(overlay.report.contains("不可用"))throw new AssertionError("fallback");
                    }
                    if(n==2&&(a.restored==null||!overlay.report.contains("返回箭头")))throw new AssertionError("arrow");
                    if(n>=3&&a.restored!=null)throw new AssertionError("unexpected repair");
                    if(n<3){
                        Bitmap pic=a.photo;
                        checkContours(pic,n,result);
                        try(FileOutputStream stream=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"before"+n+".png"))){
                            a.cut.compress(Bitmap.CompressFormat.PNG,100,stream);
                        }
                        if(a.restored!=null){
                            runOnMainSync(()->a.patch.setChecked(false));
                            if(a.photo!=a.cut)throw new AssertionError("repair off");
                            runOnMainSync(()->a.patch.setChecked(true));
                            if(a.photo!=pic)throw new AssertionError("repair on");
                            int diff=0;
                            for(int y=0;y<pic.getHeight();y++)for(int x=0;x<pic.getWidth();x++){
                                int f=pic.getPixel(x,y),b=a.cut.getPixel(x,y);
                                if((f>>>24)<(b>>>24))throw new AssertionError("lost alpha");
                                if(f!=b)diff++;
                            }
                            result.putInt("changed"+n,diff);
                        }
                        if(n==2){
                            BrushView brush=new BrushView(a,pic);
                            Canvas mark=new Canvas(brush.marks);
                            Paint pen=new Paint();pen.setColor(Color.WHITE);
                            mark.drawCircle(pic.getWidth()*.5f,pic.getHeight()*.54f,14,pen);
                            Bitmap drawn=brush.repair();
                            if(!brush.method.contains("LaMa")||drawn.getWidth()!=pic.getWidth())throw new AssertionError("brush");
                            mark.drawColor(Color.WHITE);
                            try{brush.repair();throw new AssertionError("large mask");}catch(IOException expected){}
                            result.putString("brush","OK");
                            Bitmap gap=Bitmap.createBitmap(256,256,Bitmap.Config.ARGB_8888);
                            gap.eraseColor(Color.rgb(40,40,40));
                            boolean[] holes=new boolean[256*256];
                            for(int y=70;y<180;y++)for(int x=120;x<135;x++){
                                gap.setPixel(x,y,0);holes[y*256+x]=true;
                            }
                            Bitmap repaired=Lama.restore(ctx,gap,null,0,0,holes);
                            int center=repaired.getPixel(128,128);
                            if((center>>>24)!=255||Focus.high(center)-Focus.low(center)>8||
                               repaired.getPixel(10,20)!=gap.getPixel(10,20))throw new AssertionError("gap/color "+Integer.toHexString(center));
                            result.putString("bridge",Integer.toHexString(center));
                        }
                        if(a.shop.engine.isEmpty())throw new AssertionError("instance model fallback "+file);
                        if(n==1&&!a.shop.note.contains("合并"))throw new AssertionError("missing panel");
                        if(n==0&&pic.getWidth()>=a.original.getWidth()*.75)throw new AssertionError("duplicate chairs");
                        if(n==2&&pic.getHeight()<a.original.getHeight()*.80)throw new AssertionError("chair clipped");
                        if(a.thumb.getContentDescription()==null)throw new AssertionError("preview");
                        if(pic==a.original||!pic.hasAlpha())throw new AssertionError("missing cutout");
                        Bitmap thumb=VisualAI.preview(a.original);
                        org.json.JSONObject payload=VisualAI.request(thumb,a.shop.excerpt());
                        String uri=payload.getJSONArray("messages").getJSONObject(1).getJSONArray("content").getJSONObject(0).getJSONObject("image_url").getString("url");
                        if(Math.max(thumb.getWidth(),thumb.getHeight())>448||!uri.startsWith("data:image/jpeg;base64,/9j/")||payload.getInt("max_tokens")!=80)throw new AssertionError("vision input");
                        java.util.HashSet<String> unique=new java.util.HashSet<>();
                        drafts.append("# ").append(name).append("\n\n");
                        for(int i=0;i<8;i++){
                            for(int len=0;len<3;len++){
                                String text=Styles.local(ctx,i,a.offer(),len);
                                if(!text.contains(name)||!text.contains("点")||text.length()>180||!unique.add(text))throw new AssertionError(text);
                                if(len==0)drafts.append("**").append(Styles.names[i]).append("**  ").append(text).append("\n\n");
                            }
                        }
                        result.putString("checked"+n,unique.size()+" drafts, image "+thumb.getWidth()+"x"+thumb.getHeight());
                        if(n==2){
                            runOnMainSync(()->a.title.setText("办公椅"));
                            if(a.facts.length()!=0)throw new AssertionError("stale facts");
                            try(FileOutputStream out=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"scripts.md"))){
                                out.write(drafts.toString().getBytes("UTF-8"));
                            }
                        }
                        try(FileOutputStream stream=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"product"+n+".png"))){
                            pic.compress(Bitmap.CompressFormat.PNG,100,stream);
                        }
                        float scale=Math.min(342f/pic.getWidth(),328f/pic.getHeight());
                        float x=n*360+180,y=178,w=scale*pic.getWidth()/2,h=scale*pic.getHeight()/2;
                        canvas.drawBitmap(pic,null,new RectF(x-w,y-h,x+w,y+h),paint);
                        canvas.drawText(name,n*360+130,382,paint);
                        if(n==2)try(FileOutputStream stream=new FileOutputStream(new File(ctx.getExternalFilesDir(null),"grid.png"))){
                            grid.compress(Bitmap.CompressFormat.PNG,100,stream);
                        }
                    }
                    if(n==2&&args.containsKey("drafts")){
                        for(int i=0;i<Styles.names.length;i++){
                            String text=new Writer(ctx).draft(ctx,name,a.facts.getText().toString(),i);
                            result.putString("style"+i,text);
                        }
                    }
                    n++;
                }
                finish(-1,result);return;
            }
            if(!DeepSeek.configured(ctx)){
                String dummy=java.util.UUID.randomUUID().toString();
                DeepSeek.save(ctx,dummy);
                if(!dummy.equals(DeepSeek.read(ctx)))throw new Exception("Keystore read");
                DeepSeek.clear(ctx);
                if(DeepSeek.configured(ctx))throw new Exception("Keystore delete");
                android.util.Log.i("Pocket","Keystore roundtrip ok");
            }
            File f=new File(ctx.getCacheDir(),"fixture.png");
            try(InputStream in=getContext().getAssets().open(args.containsKey("brush")?"Toothbrush.png":"Shop.png");FileOutputStream out=new FileOutputStream(f)){
                byte[] buf=new byte[65536];int n;while((n=in.read(buf))>0)out.write(buf,0,n);
            }
            runOnMainSync(()->a.onActivityResult(2,-1,new Intent().setData(Uri.fromFile(f))));
            Thread scan=a.worker;if(scan!=null)scan.join();waitForIdleSync();
            String name=a.title.getText().toString(),facts=a.facts.getText().toString();
            android.util.Log.i("Pocket","Vision "+name+" "+facts+" cut="+a.isolate.isChecked()+" motion="+a.motion.getSelectedItemPosition());
            android.util.Log.i("Pocket","Box "+a.region+" "+a.photo.getWidth()+" x "+a.photo.getHeight()+" OCR lines "+a.shop.lines.size());
            if(!a.isolate.isChecked())throw new IOException("vision failed");
            if(!args.containsKey("brush")){
                if(a.shop.region==null || a.shop.lines.isEmpty())throw new IOException("shop failed");
                if(!name.replace(" ","").equalsIgnoreCase("AirPodsPro3"))throw new IOException("OCR model name");
            }
            if(args.containsKey("crop")){
                Rect before=new Rect(a.region);
                runOnMainSync(()->a.cropButton.performClick());waitForIdleSync();
                sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK);waitForIdleSync();
                runOnMainSync(()->{
                    BoxView v=new BoxView(a,a.sourcePage,a.region);
                    Bitmap canvas=Bitmap.createBitmap(600,900,Bitmap.Config.ARGB_8888);
                    v.layout(0,0,600,900);v.draw(new Canvas(canvas));
                    float x=v.display.left+v.box.left*v.scale,y=v.display.top+v.box.top*v.scale;
                    android.widget.FrameLayout parent=new android.widget.FrameLayout(a);
                    parent.addView(v);
                    long time=SystemClock.uptimeMillis();
                    for(int i=0;i<3;i++){
                        android.view.MotionEvent event=android.view.MotionEvent.obtain(time,time+i*40,new int[]{0,2,1}[i],x-(i==0?0:9),y,0);
                        v.onTouchEvent(event);event.recycle();
                    }
                    Rect moved=new Rect();v.box.roundOut(moved);a.analyze(a.sourcePage,moved);
                });
                Thread t=a.worker;if(t!=null)t.join();waitForIdleSync();
                if(a.region.left>=before.left||!a.isolate.isChecked())throw new Exception("manual crop");
                runOnMainSync(()->a.ocrButton.performClick());waitForIdleSync();
                sendKeyDownUpSync(android.view.KeyEvent.KEYCODE_BACK);waitForIdleSync();
                result.putString("manual",before+" -> "+a.region+" OCR lines "+a.shop.lines.size());finish(-1,result);return;
            }
            if(a.photo==null)throw new IOException("photo");
            if(args.containsKey("other")){
                for(int i:new int[]{0,2,3,4,5}){
                    final int action=i;
                    runOnMainSync(()->{
                        a.motion.setSelection(action);a.script.setText("这款薄荷绿牙刷，白色和青绿色的刷毛搭配在一起。");a.start(false);
                    });
                    a.worker.join();waitForIdleSync();
                    android.util.Log.i("Pocket","Action "+i+" "+a.status.getText());
                }
            }else{
                String draft=args.containsKey("brush")?new Writer(ctx).draft(ctx,name,facts):
                    "选耳机的时候，你会先看哪里？今天带大家看看这款白色耳机。先看圆润的充电盒，再看耳机上的黑色细节。你喜欢这种简洁的黑白搭配吗？";
                android.util.Log.i("Pocket","Draft "+draft);
                runOnMainSync(()->{a.script.setText(draft);a.start(false);});
                a.worker.join();waitForIdleSync();
            }
            result.putString("status",a.status.getText().toString());
            finish(-1,result);
        }catch(Throwable e){result.putString("error",android.util.Log.getStackTraceString(e));finish(0,result);}
    }
}


