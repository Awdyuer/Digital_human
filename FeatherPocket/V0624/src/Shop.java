package cn.feather.pocket;

import android.content.Context;
import android.graphics.*;
import ai.onnxruntime.*;
import java.io.*;
import java.nio.*;
import java.util.*;

final class Shop {
    final List<String> lines=new ArrayList<>();
    final List<Rect> boxes=new ArrayList<>();
    Rect region;
    int variationTop;
    Repair overlays=new Repair();
    final List<Rect> photoLabels=new ArrayList<>();
    // Anchor the hero image to the variant strip or repeated product labels inside it.
    void refine(int w,int h){
        if(!screen)return;
        if(variationTop>w*.85&&variationTop<w*1.26){
            int end=Math.min(w,variationTop-w/40);
            if(category(String.join(" ",titles)).matches("椅套|办公椅|沙发套")){
                // Keep the furnishing around a fitted accessory. Find the bright vertical gutter of a detail inset.
                region=new Rect(0,w/14,w,end);
            }else if(region!=null&&region.width()<w*.8){
                int pad=w/16;
                region=new Rect(0,Math.max(0,region.top-pad/2),w*3/4,Math.min(end,region.bottom+pad));
            }else if(region==null)region=new Rect(0,w/10,w,end);
        }
        if(region==null&&!photoLabels.isEmpty()){
            Rect label=photoLabels.get(0);
            int y=label.centerY();
            region=new Rect(w/5,Math.max(0,y-w*36/100),w*3/4,Math.min(h,y+w/14));
        }
    }
    String engine="",visual="",note="";
    boolean screen,toothbrush,darkSupports;
    final List<String> titles=new ArrayList<>();
    String evidence="";
    // Prefer product nouns in long title rows. Join fragments split by the detector.
    static String category(String text){
        String raw=text.toLowerCase(Locale.ROOT).replace("×","x").replaceAll("[^a-z0-9ก-๛一-龥]","");
        if(raw.matches(".*(ปลั[๊้]?กไฟ|ปลั[๊้]?กพ่วง|รางปลั๊ก|ปลั้กไฟ|powerstrip|extensionsocket|extensionboard|surgeprotector|插线板|插排).*"))return "插线板";
        if(raw.matches(".*(กาต้มน้ำ|กาต้มน้ํา|กาน้ำไฟฟ้า|กาต้มน|electric(kettle|waterboiler)|电热水壶).*"))return "电热水壶";
        if(raw.matches(".*(หม้อนึ่ง|หม้อซึ้ง|ซึ้งนึ่ง|ชุดนึ่ง|หม้อนึง|steamerpot|foodsteamer|steamcooker|蒸锅).*"))return "蒸锅";
        if(raw.matches(".*(รูบิค|รูบิก|rubikscube|rubikcube|magiccube|speedcube|魔方).*"))return raw.contains("3x3")||raw.contains("三阶")?"三阶魔方":"魔方";
        if(raw.matches(".*(รองเท้า.{0,12}ผ้าใบ|canvasshoes?|帆布鞋).*"))return "帆布鞋";
        if(raw.contains("รองเท้านักเรียน"))return "学生鞋";
        if(raw.contains("รองเท้า"))return "鞋子";
        if(raw.contains("เก้าอี้พับ"))return "折叠椅";
        if(raw.contains("ผ้าคลุมเก้าอี้"))return "椅套";
        if(raw.contains("โซล่าเซลล์")&&raw.contains("ไฟ"))return "太阳能灯";
        String t=text.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9一-龥]","").replace("cha1r","chair").replace("chalr","chair");
        if(t.matches(".*(chair(arm|seat|back)?covers?|chairslipcover|椅套|椅罩).*"))return "椅套";
        if(t.matches(".*(sofacover|沙发套).*"))return "沙发套";
        if(t.matches(".*(chair(cushion|pad)|椅垫).*"))return "坐垫";
        if(t.matches(".*(fold(ing|able)(lounge|camping|outdoor)?chair|campingchair|fieldchair|折叠椅|露营椅).*"))return "折叠椅";
        if(t.matches(".*(solar(led|outdoor|garden|street|flood)?lights?|太阳能.{0,4}灯).*"))return "太阳能灯";
        if(t.matches(".*(officechair|computerchair|办公椅|电脑椅).*"))return "办公椅";
        if(t.matches(".*(phonecase|手机壳).*"))return "手机壳";
        String extra=Offer.category(t);if(!extra.isEmpty())return extra;
        if(t.matches(".*(toothbrush|牙刷).*"))return "牙刷";
        return "";
    }
    String excerpt(){
        List<String> pool=new ArrayList<>(titles);
        for(String line:lines)if(!pool.contains(line)&&(!screen||!category(line).isEmpty()||line.toLowerCase(Locale.ROOT).contains("airpods")))pool.add(line);
        pool.removeIf(x->x.length()<4||x.matches("(?i).*(voucher|shipping|claim|sold|reviewed|flash.?sale|discount|shopee|variations|spend|add to cart|chat now|order arrives|限时|优惠|券满|红包|省钱卡|领取|已售|等待商品|未识别|满减|运费|订单|电话|地址|@|https?://|[0-9]{7}).*"));
        pool.sort(Comparator.comparingInt((String x)->category(x).isEmpty()?0:-1).thenComparingInt(x->-x.length()));
        String model=modelName().replace(" ","").toLowerCase(Locale.ROOT);
        StringBuilder summary=new StringBuilder();
        for(String line:pool){
            if(summary.length()>0)summary.append(" / ");
            summary.append(line);
            if(summary.length()>=60||!category(line).isEmpty()||
                (!model.isEmpty()&&line.replace(" ","").toLowerCase(Locale.ROOT).contains(model)))break;
        }
        return summary.substring(0,Math.min(96,summary.length()));
    }
    String product(){
        String text=String.join(" ",titles);
        String name=category(text);
        if(!name.isEmpty()){evidence="标题匹配";return name;}
        for(String line:lines){
            String key=line.replace(" ","").toLowerCase(Locale.ROOT);
            if(key.contains("airpods")&&key.matches(".*[0-9].*")){
                String model=modelName();
                if(model.toLowerCase(Locale.ROOT).replace(" ","").contains("airpods")){
                    evidence="重复型号";return model;
                }
            }
        }
        String model=modelName();
        if(!model.isEmpty()&&model.matches("(?i).*(pro|plus|max|ultra|mini|series|[a-z]{4,}[0-9]{2,}).*")
                &&!model.matches("(?i).*(off|sold|sale|voucher|free|shipping).*")){
            evidence="重复型号";return model;
        }
        for(String line:lines){
            name=category(line);
            if(!name.isEmpty()&&!name.equals("办公椅")){evidence="页面关键词";return name;}
        }
        return "";
    }
    private static FloatBuffer run(OrtEnvironment env,OrtSession net,Bitmap src,Rect area,int w,int h,boolean det)throws Exception{
        Bitmap b=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(b);canvas.drawColor(Color.WHITE);
        canvas.drawBitmap(src,area,new Rect(0,0,w,h),new Paint(Paint.FILTER_BITMAP_FLAG));
        int n=w*h;int[] p=new int[n];b.getPixels(p,0,w,0,0,w,h);b.recycle();
        float[] data=new float[3*n],mean={.485f,.456f,.406f},std={.229f,.224f,.225f};
        for(int i=0;i<n;i++)for(int c=0;c<3;c++){
            float value=((p[i]>>(8*c))&255)/255f;
            data[c*n+i]=det?(value-mean[c])/std[c]:value*2-1;
        }
        try(OnnxTensor x=OnnxTensor.createTensor(env,FloatBuffer.wrap(data),new long[]{1,3,h,w});
            OrtSession.Result r=net.run(Collections.singletonMap("x",x))){
            return ((OnnxTensor)r.get(0)).getFloatBuffer();
        }
    }
    void scan(Context ctx,Bitmap src)throws Exception{
        int sw=src.getWidth(),sh=src.getHeight();
        int w=Math.max(32,32*Math.round(30f*sw/Math.max(sw,sh))),h=Math.max(32,32*Math.round(30f*sh/Math.max(sw,sh)));
        OrtEnvironment env=OrtEnvironment.getEnvironment();
        try(OrtSession.SessionOptions opt=new OrtSession.SessionOptions()){
            opt.setIntraOpNumThreads(3);opt.setCPUArenaAllocator(false);
            try(OrtSession net=env.createSession(Host.asset(ctx.getAssets(),"ocr_det.onnx"),opt)){
                FloatBuffer map=run(env,net,src,null,w,h,true);
                int[] fifo=new int[w*h];
                boolean[] hot=new boolean[w*h];
                for(int i=0;i<hot.length;i++)hot[i]=map.get(i)>.32f;
                for(int i=0;i<hot.length;i++)if(hot[i]){
                    int count=1;fifo[0]=i;hot[i]=false;
                    int l=w,r=0,t=h,b=0;
                    for(int j=0;j<count;j++){
                        int x=fifo[j]%w,y=fifo[j]/w;
                        l=Math.min(x,l);r=Math.max(x,r);t=Math.min(t,y);b=Math.max(b,y);
                        for(int dy=-1;dy<=1;dy++)for(int dx=-1;dx<=1;dx++){
                            if(x+dx<0||x+dx>=w||y+dy<0||y+dy>=h)continue;
                            int k=fifo[j]+dx+dy*w;
                            if(hot[k]){hot[k]=false;fifo[count++]=k;}
                        }
                    }
                    if(r-l>=8&&b-t>=4&&count>32&&r-l>b-t)
                        boxes.add(new Rect(l*sw/w,t*sh/h,(r+1)*sw/w,(b+1)*sh/h));
                }
            }
            boxes.sort(Comparator.comparingInt(a->a.top));
            screen=sh>sw*1.12 && boxes.size()>=5;
            if(screen){
                region=locate(src);
                // Scan lower title rows before badges, overlays and thumbnails.
                boxes.sort(Comparator.comparingInt((Rect b)->b.centerY()>sh*.5&&b.centerY()<sh*.87&&b.height()>=sw*.012?0:1)
                    .thenComparingInt(b->b.top));
            }
            if(boxes.isEmpty())return;
            Render.check();
            String[] keys=(new String(Host.asset(ctx.getAssets(),"ocr_keys.txt"),"UTF-8")+"\n ").split("\n");
            try(OrtSession net=env.createSession(Host.asset(ctx.getAssets(),"ocr_rec.onnx"),opt)){
                int attempts=0; for(Rect box:boxes){
                    Render.check();if(lines.size()>=48||attempts++>=72)break;
                    if(screen&&box.bottom<sh*.05)continue;
                    Rect area=new Rect(box);
                    int margin=Math.round(area.height()*.83f);
                    area.inset(-margin,-margin);area.intersect(0,0,sw,sh);
                    int width=Math.max(48,Math.min(1152,Math.round(48f*area.width()/area.height())));
                    FloatBuffer out=run(env,net,src,area,width,48,false);
                    int classes=keys.length+1,last=-1,chars=0;
                    double score=0;StringBuilder sb=new StringBuilder();
                    for(int k=0;k+classes<=out.limit();k+=classes){
                        int best=0;
                        for(int j=1;j<classes;j++)if(out.get(k+j)>out.get(k+best))best=j;
                        if(best!=0&&best!=last){sb.append(keys[best-1]);chars++;score+=out.get(k+best);}
                        last=best;
                    }
                    String text=sb.toString().trim();
                    if(chars>0&&score/chars>.56&&text.length()>1){
                        if(!lines.contains(text))lines.add(text);
                        if(text.toLowerCase(Locale.ROOT).contains("variations available"))variationTop=box.top;
                        if(box.centerY()>sw*.4&&box.centerY()<sw&&box.centerX()>sw*.2&&box.centerX()<sw*.75
                            &&!category(text).isEmpty())photoLabels.add(box);
                        if(screen&&box.centerY()>sh*.5&&box.centerY()<sh*.87&&box.height()>=sw*.012)
                            titles.add(text);
                    }
                }
            }
            if(screen){
                try(OrtSession th=env.createSession(Host.asset(ctx.getAssets(),"th.onnx"),opt)){
                    String[] lex=(new String(Host.asset(ctx.getAssets(),"th_keys.txt"),"UTF-8")+"\n ").split("\n");
                    List<String> extra=new ArrayList<>();
                    for(Rect b:boxes){
                        if(b.centerY()<sh*.49||b.centerY()>sh*.88||b.width()<sw*.075||b.height()<sw*.009)continue;
                        Render.check();
                        Rect a=new Rect(b);int pad=Math.round(b.height()*.73f);
                        a.inset(-pad,-pad);a.intersect(0,0,sw,sh);
                        int width=Math.min(1536,Math.max(64,Math.round(48f*a.width()/a.height())));
                        FloatBuffer probs=run(env,th,src,a,width,48,false);
                        int size=lex.length+1,last=-1,n=0;double conf=0;
                        StringBuilder word=new StringBuilder();
                        for(int k=0;k+size<=probs.limit();k+=size){
                            int best=0;
                            for(int i=1;i<size;i++)if(probs.get(k+i)>probs.get(k+best))best=i;
                            if(best!=0&&last!=best){word.append(lex[best-1]);n++;conf+=probs.get(k+best);}
                            last=best;
                        }
                        String line=word.toString().trim();
                        if(n>=3&&conf/n>.65&&!extra.contains(line)&&!line.matches(".*[一-龥].*"))extra.add(line);
                        if(extra.size()>=22)break;
                    }
                    titles.addAll(0,extra);
                    for(String line:extra)if(!lines.contains(line))lines.add(line);
                }catch(OrtException err){android.util.Log.w("Pocket","Thai OCR",err);}
            }
            refine(sw,sh);
            if(screen&&sh>sw*1.75&&category(String.join(" ",titles)).matches(".*鞋|鞋子|蒸锅|电热水壶|.*魔方")){
                region=new Rect(0,0,sw,sw);
            }
            if(screen&&region!=null&&variationTop>0&&region.width()==sw&&category(String.join(" ",titles)).matches("椅套|办公椅|沙发套"))
                Focus.trimInset(src,region);
        }
    }
    // Find a large photo between text rows, then trim coloured header and footer strips.
    Rect locate(Bitmap src){
        int w=src.getWidth(),h=src.getHeight(),start=0,top=0,bot=0;
        for(Rect b:boxes){
            if(b.top-start>bot-top&&start<h*.55){top=start;bot=b.top;}
            start=Math.max(start,b.bottom);
        }
        if(bot-top<w*.26)return null;
        int[] row=new int[w];
        for(int y=top;y<bot;y++){
            src.getPixels(row,0,w,0,y,w,1);int vivid=0;
            for(int p:row)if(Math.max(Color.red(p),Math.max(Color.green(p),Color.blue(p)))-Math.min(Color.red(p),Math.min(Color.green(p),Color.blue(p)))>85)vivid++;
            if(y-top<w*.065&&vivid>w*.035)top=y+1;
            else if(y>bot-w*.095&&vivid>w*.45){bot=y;break;}
        }
        int pad=Math.max(1,w/290);top+=pad;bot-=pad;
        if(bot-top<w*.24)return null;
        int width=Math.min(w,Math.round((bot-top)*1.1f));
        int x=(w-width)/2;
        return new Rect(x,top,x+width,bot);
    }
    // Prefer a short, repeated alphanumeric model string over promotional text.
    String modelName(){
        for(String s:lines){
            if(!s.matches("(?=.*[A-Za-z]{3})(?=.*[0-9])[A-Za-z0-9 .-]{4,20}"))continue;
            String shortName=s.replace(" ","").toLowerCase(Locale.ROOT);
            if(shortName.startsWith("sku"))continue;
            for(String title:lines){
                if(title.equals(s)||!title.replace(" ","").toLowerCase(Locale.ROOT).contains(shortName))continue;
                StringBuilder pattern=new StringBuilder("(?i)");
                for(char c:shortName.toCharArray())pattern.append(java.util.regex.Pattern.quote(String.valueOf(c))).append(" *");
                java.util.regex.Matcher m=java.util.regex.Pattern.compile(pattern.toString()).matcher(title);
                if(m.find())return m.group().trim();
            }
        }
        return "";
    }
    static int border(Bitmap b){
        int[] r=new int[256],g=new int[256],blue=new int[256];
        int w=b.getWidth(),h=b.getHeight();
        for(int i=0;i<w+h;i++)for(int edge=0;edge<2;edge++){
            int p=i<w?b.getPixel(i,edge*(h-1)):b.getPixel(edge*(w-1),i-w);
            r[Color.red(p)]++;g[Color.green(p)]++;blue[Color.blue(p)]++;
        }
        return Color.rgb(median(r,w+h),median(g,w+h),median(blue,w+h));
    }
    static int median(int[] hist,int n){
        for(int i=0;i<256;i++)if((n-=hist[i])<=0)return i;
        return 255;
    }
}
