package cn.feather.pocket;
import android.app.*;
import android.content.*;
import android.net.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.provider.*;
import android.database.Cursor;
import java.io.*;
import java.util.*;

public class Main extends Activity {
    final int ink=0xff151518,muted=0xff656570,green=0xff0066d6,pale=0xffe8f2ff,white=Color.WHITE;
    LinearLayout page; TextView file,status; Button select,go,play,demo;
    ProgressBar bar; Uri uri,result; Thread worker;
    EditText script;
    TextView scriptCount;
    ScrollView scroll;
    Button high,clearVoice,preview,write,importMode;
    LinearLayout editor,uploads;
    SeekBar rate;
    boolean typing=true;
    int voice=11,englishVoice=0;
    Button maple,sol;
    void english(int id){
        stopSound();englishVoice=id;reset();
        style(maple,id==0);style(sol,id==1);
        getPreferences(MODE_PRIVATE).edit().putInt("englishVoice",id).apply();
    }
    android.media.MediaPlayer player;
    String cacheKey="";
    File speech,monitor;
    int tone=1;
    final Button[] rates=new Button[3];
    final int[] fpsOptions={25,30,50};
    int selectedFps=30;
    final Button[] tones=new Button[3];
    void selectTone(int index){
        stopSound();tone=index;
        for(int i=0;i<tones.length;i++)style(tones[i],i==index);
        reset();
    }
    static final String EXAMPLE="大家好，今天我们用一个小纸盒，演示拿到包装以后怎么检查。先看外盒，上下左右转一圈。再试试盒盖好不好打开。";
    Bitmap photo,original,cut,sourcePage,restored;
    Switch patch;
    Button brush;
    TextView repairStatus;
    void displayProduct(){
        boolean useCut=isolate.isChecked();
        brush.setEnabled(worker==null&&(useCut||original==cut));
        patch.setEnabled(restored!=null&&(useCut||original==cut));
        photo=patch.isEnabled()&&patch.isChecked()?restored:useCut?cut:original;
        thumb.setImageBitmap(photo);reset();
    }
    void brushDialog(){
        if(worker!=null||photo==null)return;
        BrushView view=new BrushView(this,photo);
        LinearLayout form=new LinearLayout(this);form.setOrientation(LinearLayout.VERTICAL);
        add(form,view,-1,(int)(getResources().getDisplayMetrics().heightPixels*.47),0);
        label(form,"涂抹遮挡和相邻缺口，离线 LaMa 将估算纹理和轮廓。请核对生成细节。",13,muted,6);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("涂抹遮挡处").setView(form)
            .setNegativeButton("取消",null).setNeutralButton("清空",null)
            .setPositiveButton("预览修复",(d,w)->runBrush(view)).create();
        dialog.show();
        dialog.getButton(-3).setOnClickListener(v->{view.marks.eraseColor(Color.TRANSPARENT);view.invalidate();});
    }
    void runBrush(BrushView view){
        stopSound();busy(true);go.setText("取消修复");
        worker=new Thread(()->{
            try{
                Bitmap result=view.repair();Render.check();
                runOnUiThread(()->{
                    if(isDestroyed()||isFinishing()||worker.isInterrupted())return;
                    ImageView preview=new ImageView(this);preview.setImageBitmap(result);preview.setAdjustViewBounds(true);
                    preview.setBackgroundColor(0xffbbcbd4);preview.setMaxHeight(getResources().getDisplayMetrics().heightPixels/2);
                    new AlertDialog.Builder(this).setTitle("是否采用修复效果？").setView(preview)
                        .setNegativeButton("否，保留原图",null).setPositiveButton("是，采用",(d,k)->{
                            restored=result;patch.setChecked(true);displayProduct();
                            repairStatus.setText("已采用"+view.method+"，取消勾选可查看修复前效果");
                        }).show();
                });
            }catch(Exception|OutOfMemoryError e){
                runOnUiThread(()->Toast.makeText(this,e instanceof IOException?e.getMessage():"修复未完成，保留原图",Toast.LENGTH_LONG).show());
            }finally{runOnUiThread(()->{worker=null;busy(false);});}
        });worker.start();
    }
    Shop shop;
    Rect region;
    Button cropButton,ocrButton;
    void cropDialog(){
        BoxView view=new BoxView(this,sourcePage,region);
        LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);
        label(body,"拖动四角调整范围，拖动框内移动位置",14,ink,6).setGravity(Gravity.CENTER);
        add(body,view,-1,(int)(getResources().getDisplayMetrics().heightPixels*.53),8);
        new AlertDialog.Builder(this).setTitle("框选商品").setView(body)
          .setPositiveButton("重新抠图",(d,w)->{
              Rect area=new Rect();view.box.roundOut(area);
              if(area.intersect(0,0,sourcePage.getWidth(),sourcePage.getHeight()))analyze(sourcePage,area);
          }).setNegativeButton("取消",null).setNeutralButton("使用全图",(d,w)->analyze(sourcePage,new Rect(0,0,sourcePage.getWidth(),sourcePage.getHeight()))).show();
    }
    void ocrDialog(){
        if(shop==null||shop.lines.isEmpty()){Toast.makeText(this,"未检测到清晰文字",Toast.LENGTH_SHORT).show();return;}
        String[] raw=shop.lines.toArray(new String[0]);
        new AlertDialog.Builder(this).setTitle("选择文字 · 请核实价格与型号").setItems(raw,(dialog,index)->{
            EditText edit=new EditText(this);edit.setText(raw[index]);
            new AlertDialog.Builder(this).setTitle("核对后使用").setView(edit)
                .setPositiveButton("设为品名",(d,w)->fillOffer(Offer.split(edit.getText().toString(),audience.getText().toString(),facts.getText().toString())))
                .setNeutralButton("加入特点",(d,w)->facts.append((facts.length()>0?"，":"")+edit.getText().toString().trim()))
                .setNegativeButton("取消",null).show();
        }).setNegativeButton("关闭",null).show();
    }
    Switch isolate;
    TextView recognition;
    ImageView thumb;
    LinearLayout details;
    EditText title,audience,facts;
    String suggestedPeople="",suggestedPoints="";
    Offer offer(){
        return Offer.split(title.getText().toString(),audience.getText().toString(),facts.getText().toString());
    }
    void fillOffer(Offer o){
        title.setText(o.item);
        audience.setText(o.people);facts.setText(o.points);
        suggestedPeople=o.people;suggestedPoints=o.points;
    }
    Button choose,remove,draft,settings,cloud;
    Switch subtitles;
    Button inspect,organize;
    DeepSeek.Reply analysis;
    String analyzedTitle="";
    void preferences(){
        new AlertDialog.Builder(this).setTitle("设置  ·  V0.6.25")
            .setItems(new String[]{"千问视觉 · 看图识货","DeepSeek · 文字写稿"},(d,i)->credentials(i==0)).show();
    }
    void credentials(boolean vl){
        DeepSeek.Credentials provider=vl?DeepSeek.vision:DeepSeek.cloud;
        stopSound();
        LinearLayout form=new LinearLayout(this);form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(24),dp(10),dp(24),0);
        label(form,vl?"阿里云百炼 API Key · 北京":"DeepSeek API Key",18,ink,0);
        label(form,vl?"千问视觉仅在确认后发送所示缩略图和标题，可能收费。密钥单独保存在本机。":"本机千问始终可离线使用。仅在确认云端写稿后发送你确认的 OCR 摘录、品名和特点，可能产生 API 费用。图片、音频和视频留在本机。",14,muted,8);
        EditText key=new EditText(this);key.setSingleLine();key.setSaveEnabled(false);
        key.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        key.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD|android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        key.setHint(provider.configured(this)?"已保存，输入新密钥可替换":"输入 API Key");
        add(form,key,-1,dp(56),8);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("设置").setView(form)
            .setPositiveButton("保存",null).setNegativeButton("取消",null)
            .setNeutralButton("清除密钥",null).create();
        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        dialog.show();
        dialog.getButton(-1).setOnClickListener(v->{
            try{provider.save(this,key.getText().toString().trim());key.setText("");dialog.dismiss();
                Toast.makeText(this,"已加密保存到此设备",Toast.LENGTH_SHORT).show();}
            catch(Exception e){key.setError("无法保存，请检查密钥格式和设备密钥库");}
        });
        dialog.getButton(-3).setEnabled(provider.configured(this));
        dialog.getButton(-3).setOnClickListener(v->{
            try{provider.clear(this);analysis=null;lastReply=null;key.setText("");dialog.dismiss();Toast.makeText(this,"已清除",Toast.LENGTH_SHORT).show();}
            catch(Exception e){key.setError("清除失败");}
        });
        dialog.setOnDismissListener(d->key.setText(""));
    }
    void visualPrompt(){
        if(!DeepSeek.vision.configured(this)){credentials(true);return;}
        if(original==null||worker!=null)return;
        Bitmap small=VisualAI.preview(original);
        LinearLayout form=new LinearLayout(this);form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(16),0,dp(16),0);
        ImageView image=new ImageView(this);image.setImageBitmap(small);
        add(form,image,-1,dp(154),0);
        EditText hint=new EditText(this);hint.setMaxLines(3);
        hint.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(96)});
        hint.setText(shop==null?"":shop.excerpt());hint.setHint("可选商品标题");
        add(form,hint,-1,-2,4);
        new AlertDialog.Builder(this).setTitle("千问视觉 · 看图识货")
            .setMessage("将下图和标题发给阿里云百炼，可能收费。请检查画面和文字中的隐私。相同选区和标题复用上次结果。")
            .setView(form).setNegativeButton("取消",null)
            .setPositiveButton("确认识别",(d,w)->inspectImage(small,hint.getText().toString().trim())).show();
    }
    void inspectImage(Bitmap image,String hint){
        if(analysis!=null&&analyzedTitle.equals(hint)){reviewImage(true);return;}
        busy(true);go.setText("取消识别");inspect.setText("正在核对图片…");
        worker=new Thread(()->{
            try{
                DeepSeek.Reply reply=DeepSeek.send(this,hint,0,image);
                Render.check();
                runOnUiThread(()->{
                    if(isDestroyed()||isFinishing()||worker.isInterrupted())return;
                    analysis=reply;analyzedTitle=hint;reviewImage(false);
                });
            }catch(Exception|OutOfMemoryError ex){
                runOnUiThread(()->Toast.makeText(this,ex instanceof IOException?ex.getMessage():"已取消或识别失败，可继续离线使用",Toast.LENGTH_LONG).show());
            }finally{
                runOnUiThread(()->{worker=null;busy(false);inspect.setText("千问视觉 · 看图识货");});
            }
        });worker.start();
    }
    void reviewImage(boolean cached){
        DeepSeek.Reply result=analysis;
        new AlertDialog.Builder(this).setTitle("核对在售商品")
            .setMessage(result.name+"\n"+result.text+"\n\n"+(cached?"本次复用，未联网":result.usage)+"\n采用后将替换品名、人群和卖点。")
            .setPositiveButton("采用结果",(d,w)->{fillOffer(Offer.split(result.name,"",result.text));})
            .setNegativeButton("保留原内容",null).show();
    }
    String lastInput="";
    DeepSeek.Reply lastReply;
    void cloudPrompt(){
        if(!DeepSeek.configured(this)){credentials(false);return;}
        Offer o=offer();String item=o.item,data=o.points;
        String ocr=shop==null?"":shop.excerpt();
        EditText input=new EditText(this);
        input.setMaxLines(6);input.setHint("请补充商品标题");
        input.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(260)});
        input.setText(((ocr.isEmpty()?"":"OCR："+ocr+"\n")+(item.isEmpty()?"":"候选："+item+"\n")+
            (o.people.isEmpty()?"":"人群："+o.people+"\n")+(data.isEmpty()?"":"卖点："+data)).trim());
        new AlertDialog.Builder(this).setTitle("DeepSeek · "+Styles.names[style.getSelectedItemPosition()])
          .setMessage("仅发送下方资料和风格指令，请删去无关或隐私信息。一次核对并写稿，可能收费。相同请求优先复用上次结果。")
          .setView(input).setPositiveButton("核对并写稿",(d,w)->{
              String info=input.getText().toString().trim();
              if(info.isEmpty()){Toast.makeText(this,"请先补充商品标题",Toast.LENGTH_SHORT).show();return;}
              generateDraft(info);
          }).setNegativeButton("取消",null).show();
    }
    Spinner style,length;
    Button motion;
    Switch smart;
    int selectedMotion=6;
    void updateMotion(int choice){
        selectedMotion=choice;
        motion.setText("主播动作     "+(Product.mixIndex(choice)>=0?"自动 · ":"")+Product.NAMES[choice]);
        if(go!=null)reset();
    }
    void actionMenu(){
        ScrollView list=new ScrollView(this);
        LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(14),0,dp(14),dp(12));list.addView(body);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("主播动作").setView(list).setNegativeButton("取消",null).create();
        label(body,"自动组合",18,ink,2);
        label(body,"按配音时长选取镜头，少于 4 秒只用开场。",13,muted,3);
        for(int i=0;i<Product.MIX.length;i++){
            int id=Product.MIX[i];int[] seq=Product.TAKES[i];
            LinearLayout row=new LinearLayout(this);row.setOrientation(LinearLayout.VERTICAL);
            row.setPadding(dp(12),dp(9),dp(8),dp(9));row.setBackground(tap(id==selectedMotion?pale:paper,13));
            add(body,row,-1,-2,7);
            label(row,Product.NAMES[id]+(id==selectedMotion?"   ✓":""),16,id==selectedMotion?green:ink,0).setTypeface(Typeface.DEFAULT_BOLD);
            label(row,Product.NAMES[seq[0]]+" → "+Product.NAMES[seq[1]]+" → "+Product.NAMES[seq[5]],12,muted,2);
            row.setOnClickListener(v->{updateMotion(id);dialog.dismiss();});
        }
        for(int group=0;group<2;group++){
            label(body,group==0?"新动作":"经典动作",18,ink,16);
            LinearLayout row=null;
            for(int i=0;i<(group==0?12:6);i++){
                final int id=group==0?7+i:i;
                if(i%3==0){row=new LinearLayout(this);add(body,row,-1,-2,8);}
                else row.addView(new Space(this),dp(6),1);
                LinearLayout tile=new LinearLayout(this);tile.setOrientation(LinearLayout.VERTICAL);
                tile.setPadding(dp(3),dp(3),dp(3),dp(7));tile.setBackground(tap(id==selectedMotion?pale:paper,12));
                row.addView(tile,new LinearLayout.LayoutParams(0,-2,1));
                ImageView still=new ImageView(this);still.setScaleType(ImageView.ScaleType.FIT_CENTER);
                try(java.io.InputStream stream=getAssets().open("pose"+id+".jpg")){still.setImageBitmap(BitmapFactory.decodeStream(stream));}
                catch(IOException ignored){}
                add(tile,still,-1,dp(126),0);
                TextView caption=label(tile,(id==selectedMotion?"✓ ":"")+Product.NAMES[id],13,id==selectedMotion?green:ink,4);
                caption.setGravity(Gravity.CENTER);
                tile.setOnClickListener(v->{updateMotion(id);dialog.dismiss();});
            }
        }
        dialog.show();
        dialog.getWindow().setLayout(getResources().getDisplayMetrics().widthPixels-dp(24),(int)(getResources().getDisplayMetrics().heightPixels*.82));
    }
    EditText field(String hint,int limit){
        EditText v=new EditText(this);
        v.setTextSize(15);v.setTextColor(ink);v.setHint(hint);v.setSingleLine();
        v.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(limit)});
        v.setPadding(dp(12),0,dp(12),0);v.setBackground(box(paper,12));v.setHintTextColor(muted);
        add(details,v,-1,dp(48),8);return v;
    }
    void productUI(LinearLayout hero){
        choose=button("添加商品图片",green,pale,v->{
            stopSound();
            startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*")
                .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_LOCAL_ONLY,true),2);
        });
        choose.setAutoSizeTextTypeWithDefaults(TextView.AUTO_SIZE_TEXT_TYPE_NONE);choose.setCompoundDrawables(symbol("add",green,25),null,symbol("next",0xff9999a4,16),null);
        choose.setCompoundDrawablePadding(dp(10));choose.setGravity(Gravity.CENTER_VERTICAL|Gravity.START);
        choose.setPadding(0,0,0,0);choose.setBackground(tap(white,10));
        motion=button("",green,white,v->actionMenu());
        motion.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);motion.setPadding(0,0,0,0);
        motion.setCompoundDrawables(symbol("play",green,25),null,symbol("next",0xff9999a4,16),null);
        motion.setCompoundDrawablePadding(dp(10));updateMotion(6);
        add(hero,motion,-1,dp(44),3);rule(hero);
        smart=toggle();smart.setText("直播间 · 智能分镜与光影");smart.setTextColor(ink);smart.setChecked(true);smart.setVisibility(View.GONE);
        smart.setOnCheckedChangeListener((v,on)->reset());add(hero,smart,-1,dp(42),2);
        add(hero,choose,-1,dp(44),3);hero.setPadding(dp(14),dp(10),dp(14),dp(4));
        details=panel(page,12);details.setVisibility(View.GONE);
        LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);add(details,row,-1,dp(110),4);
        thumb=new ImageView(this);thumb.setBackground(box(paper,12));thumb.setScaleType(ImageView.ScaleType.FIT_CENTER);
        thumb.setPadding(dp(6),dp(6),dp(6),dp(6));thumb.setContentDescription("查看商品抠图大图");
        thumb.setOnClickListener(v->{
            if(photo==null||worker!=null)return;
            ImageView large=new ImageView(this);large.setAdjustViewBounds(true);
            large.setBackgroundColor(0xffb9ccd6);large.setImageBitmap(photo);
            large.setMaxHeight((int)(getResources().getDisplayMetrics().heightPixels*.62));
            new AlertDialog.Builder(this).setTitle(isolate.isChecked()?"抠图预览":"商品选区")
                .setView(large).setPositiveButton("完成",null)
                .setNeutralButton("调整选区",(d,k)->cropDialog()).show();
        });
        add(row,thumb,dp(98),-1,0);
        LinearLayout actions=new LinearLayout(this);actions.setOrientation(LinearLayout.VERTICAL);
        actions.setPadding(dp(12),0,0,0);add(row,actions,-1,-1,0);
        label(actions,"商品预览",16,ink,0).setTypeface(Typeface.DEFAULT_BOLD);
        label(actions,"点图片查看大图",13,muted,3);
        remove=button("移除商品",0xffcd3029,white,v->setPhoto(null));remove.setTextSize(13);remove.setPadding(0,0,0,0);
        add(actions,remove,-1,dp(44),0);
        editPhoto=button("图片调整与文字识别 ﹀",green,pale,v->{
            boolean open=tools.getVisibility()!=View.VISIBLE;
            tools.setVisibility(open?View.VISIBLE:View.GONE);
            editPhoto.setText(open?"收起图片工具  ︿":"图片调整与文字识别 ﹀");
        });
        add(details,editPhoto,-1,dp(44),6);
        tools=new LinearLayout(this);tools.setOrientation(LinearLayout.VERTICAL);add(details,tools,-1,-2,0);tools.setVisibility(View.GONE);
        cropButton=button("手动框选",green,pale,v->cropDialog());
        ocrButton=button("识别文字",green,white,v->ocrDialog());
        pair(tools,cropButton,ocrButton,8);
        isolate=toggle();isolate.setText("自动抠图");isolate.setTextColor(ink);add(tools,isolate,-1,dp(40),2);
        patch=toggle();patch.setText("使用修复图");patch.setTextColor(ink);
        brush=button("涂抹修复",green,pale,v->brushDialog());
        LinearLayout fixRow=new LinearLayout(this);fixRow.setOrientation(LinearLayout.VERTICAL);add(tools,fixRow,-1,dp(92),2);
        fixRow.addView(patch,new LinearLayout.LayoutParams(-1,dp(44)));
        add(fixRow,brush,-1,dp(44),4);
        repairStatus=label(tools,"",12,muted,4);
        isolate.setOnCheckedChangeListener((v,on)->displayProduct());
        patch.setOnCheckedChangeListener((v,on)->displayProduct());
        recognition=label(details,"",13,muted,9);
        inspect=button("千问视觉 · 看图识货",green,pale,v->visualPrompt());
        add(tools,inspect,-1,dp(44),5);
        label(details,"商品名称",13,muted,10);
        title=field("如运动鞋、椅套",40);
        label(details,"目标人群",13,muted,8);
        audience=field("如通勤族、跑步爱好者",28);
        label(details,"商品卖点",13,muted,8);
        facts=field("如红色鞋面、白色鞋底",80);
        organize=button("整理商品信息",green,pale,v->{
            Offer o=offer();
            if(o.item.isEmpty()){title.setError("仅识别到人群或特点，请补充具体商品");return;}
            fillOffer(o);
        });
        add(details,organize,-1,dp(44),8);rule(details);
        android.text.TextWatcher invalidate=new android.text.TextWatcher(){
            String previous="";
            public void afterTextChanged(android.text.Editable s){
                if(!previous.isEmpty()&&!previous.equals(s.toString())){
                    if(facts.getText().toString().equals(suggestedPoints)||facts.getText().toString().equals(Styles.details(previous)))facts.setText("");
                    if(audience.getText().toString().equals(suggestedPeople))audience.setText("");
                    suggestedPeople=suggestedPoints="";
                }
                previous=s.toString();reset();
            }
            public void beforeTextChanged(CharSequence t,int s,int c,int a){}
            public void onTextChanged(CharSequence t,int s,int b,int c){}
        };
        title.addTextChangedListener(invalidate);
        label(details,"口播风格与时长",13,muted,10);
        style=new Spinner(this);
        ArrayAdapter<String> presets=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,Styles.names);
        presets.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        style.setAdapter(presets);add(details,style,-1,dp(48),2);
        length=new Spinner(this);
        ArrayAdapter<String> lengths=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,new String[]{"约 15 秒 · 精简","约 20 秒 · 标准","约 30 秒 · 展开"});
        lengths.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        length.setAdapter(lengths);add(details,length,-1,dp(44),1);
        draft=button("离线写稿 · 带货模板",white,green,v->generateDraft(null));
        add(details,draft,-1,dp(44),10);
        cloud=button("DeepSeek · 核对并写稿",green,pale,v->cloudPrompt());
        add(details,cloud,-1,dp(44),6);
        subtitles=toggle();subtitles.setText("动态字幕");subtitles.setChecked(true);
        subtitles.setTextColor(ink);subtitles.setOnCheckedChangeListener((v,on)->reset());

        label(details,"请核对品名和卖点后再采用草稿。",12,muted,5);
    }
    Uri originalUri;
    void setPhoto(Bitmap next){setPhoto(next,null);}
    void setPhoto(Bitmap next,Uri originalFile){
        originalUri=originalFile;
        stopSound();reset();
        tools.setVisibility(View.GONE);editPhoto.setText("图片调整与文字识别 ﹀");

        if(photo==null && next!=null && script.getText().toString().equals(EXAMPLE))script.setText("");
        if(photo!=null){title.setText("");facts.setText("");audience.setText("");}
        shop=null;sourcePage=original=photo=next;cut=restored=null;patch.setChecked(false);repairStatus.setText("");isolate.setChecked(false);thumb.setImageBitmap(next);

        smart.setVisibility(next==null?View.GONE:View.VISIBLE);
        details.setVisibility(next==null?View.GONE:View.VISIBLE);
        choose.setText(next==null?"添加商品图片":"更换商品图片");
        go.setText(next==null?"生成口播视频":"生成商品视频");
        if(script.length()>0 && next!=null)status.setText("已保留原稿，请核对是否与商品一致");
        if(next!=null)analyze(next,null);
    }
    void analyze(Bitmap source,Rect manual){
        stopSound();reset();
        busy(true);recognition.setText("本机正在识别文字并定位商品…");go.setText("取消识别");
        worker=new Thread(()->{
            Shop page=manual==null?new Shop():shop;
            if(manual==null)try{page.scan(this,source);}
            catch(Exception|LinkageError|OutOfMemoryError e){android.util.Log.w("Pocket","OCR unavailable");}
            Rect area=manual!=null?manual:page.region==null?new Rect(0,0,source.getWidth(),source.getHeight()):page.region;
            Vision v=new Vision();v.cut=source;
            if(page.screen)v.name=page.product();
            Bitmap selected=source;
            try{
                Render.check();
                selected=Bitmap.createBitmap(source,area.left,area.top,area.width(),area.height());
                v.cut=selected;
                page.engine="";page.note="";
                page.overlays=new Repair();
                if(page.screen&&manual==null){
                    try{page.overlays=Repair.find(source,area);}
                    catch(RuntimeException|OutOfMemoryError err){android.util.Log.w("Pocket","Overlay detection unavailable");}
                }
                Bitmap detected=null;
                if(manual==null&&selected.getWidth()>=96&&selected.getHeight()>=96){
                    try{detected=new Instances(selected).extract(this,page,v.name);}
                    catch(InterruptedException ex){Thread.currentThread().interrupt();throw ex;}
                    catch(Exception|LinkageError|OutOfMemoryError ex){android.util.Log.w("Pocket","Instance fallback",ex);}
                }
                Render.check();
                v.cut=detected!=null?detected:Vision.isolate(this,selected,manual==null?page:null);
                // Earbuds, lid and case are a kit. A single instance often gives only the case.
                if(manual==null&&page.screen&&page.region!=null){
                    String labels=String.join("",page.lines).replace(" ","").toLowerCase(java.util.Locale.ROOT);
                    boolean kit=labels.contains("airpods")||labels.contains("耳机")||labels.contains("earbuds");
                    boolean cropped=v.cut.getHeight()<selected.getHeight()*.52f&&v.cut.getWidth()>selected.getWidth()*.67f;
                    if(kit||cropped){
                        Bitmap group=Vision.isolate(this,selected);
                        if(group!=selected&&group.getHeight()>v.cut.getHeight()*1.18f&&group.getWidth()>=v.cut.getWidth()*.67f){
                            v.cut=Focus.trimHaze(group);page.note+=" · 已合并多部件";
                        }
                    }
                }
                if(detected==null&&page.screen&&manual==null&&page.region!=null&&(v.cut==selected||v.cut.getHeight()<selected.getHeight()*.48)){
                    Render.check();
                    Bitmap retry=Focus.retry(this,selected);
                    if(retry!=null&&retry.getHeight()>=selected.getHeight()*.48&&(v.cut==selected||retry.getHeight()>v.cut.getHeight()))v.cut=retry;
                }
                Render.check();
                try{page.overlays.enhance(this,v.cut,selected);}catch(RuntimeException|OutOfMemoryError err){page.overlays.report="修复跳过，保留抠图";}
                Render.check();
                if(v.cut!=selected)try{
                    v.cut=FineCut.run(this,originalUri,source,area,selected,v.cut,page,v.name);
                }catch(InterruptedException e){throw e;}
                catch(Exception|OutOfMemoryError e){android.util.Log.w("Pocket","Refine fallback",e);}
                Render.check();v.facts=Vision.colors(v.cut);
                if(page.screen&&manual==null)v.facts=Styles.details(v.name);
                if(!page.screen||manual!=null||page.region!=null){
                    String imageName=Vision.classify(this,detected!=null&&v.name.isEmpty()?detected:selected,page.screen,page);
                    if(v.name.isEmpty())v.name=imageName;
                }
            }catch(Exception|LinkageError|OutOfMemoryError e){android.util.Log.w("Pocket","Vision unavailable");}
            boolean cancelled=Thread.currentThread().isInterrupted();
            Bitmap raw=selected;
            runOnUiThread(()->{
                worker=null;busy(false);
                if(isDestroyed())return;
                if(cancelled&&manual!=null){recognition.setText("已取消，保留上次选区");return;}
                analysis=null;shop=page;region=area;original=raw;cut=cancelled?raw:v.cut;
                restored=cancelled?null:page.overlays.fixed;
                isolate.setEnabled(cut!=raw);isolate.setChecked(cut!=raw);
                patch.setChecked(restored!=null);displayProduct();
                String info=cancelled?"":page.overlays.report.replaceFirst("^ · ","");
                repairStatus.setText(restored!=null?info+"。修复为估算，取消勾选可对比":info.isEmpty()?"有残留图标时可涂抹修复":info);
                ocrButton.setText("识别文字  "+page.lines.size());
                if(manual==null||title.length()==0){
                    fillOffer(cancelled?Offer.split("","",""):Offer.fromImage(v.name,v.facts,String.join(" ",page.titles)));
                }else if(facts.length()==0||facts.getText().toString().equals(suggestedPoints)){
                    suggestedPoints=Offer.clean(v.facts);facts.setText(suggestedPoints);
                }
                recognition.setText(cancelled?"已取消，请核对图片":(cut==raw?"保留原图":"已抠图")+"  ·  "+
                    (title.length()==0?"请填写商品名称":"请核对商品信息"));
                if(!cancelled)repairStatus.append((page.visual.isEmpty()?"":"\n图像候选："+page.visual)+
                    ("椅套".equals(v.name)?"\n标题指向椅套，请核对规格":"")+(manual==null?page.note:""));
            });
        });worker.start();
    }
    static String manuscriptSize(CharSequence text){
        return Character.codePointCount(text,0,text.length())+" 字";
    }
    AlertDialog reviewDraft(DeepSeek.Reply reply,boolean online,int preset,String note){
        String item=title.getText().toString().trim();
        Offer original=offer();
        Offer next=online?Offer.split(reply.name,"",""):original;
        boolean changedProduct=!original.item.equals(next.item);
        boolean replaceName=!next.item.isEmpty()&&!item.equals(next.item);
        String heading=Styles.names[preset]+"  ·  "+manuscriptSize(reply.text);
        if(!online)note="商品："+next.item+(original.people.isEmpty()?"":"  ·  人群："+original.people)+"\n";
        String tip=replaceName?(changedProduct?"采用后更新品名，并重置原商品的人群与卖点。":"采用后同步整理商品资料，正文仍可编辑。"):"采用后仍可编辑。";
        return new AlertDialog.Builder(this).setTitle("是否采用这份草稿？")
            .setMessage(heading+"\n"+note+"\n"+reply.text+"\n\n"+tip)
            .setNegativeButton("否，保留原稿",null)
            .setPositiveButton("是，采用",(d,w)->{
                if(replaceName){
                    if(changedProduct)fillOffer(Offer.split(next.item,"",Styles.details(next.item)));
                    else fillOffer(original);
                }
                page.requestFocus();
                script.setText(reply.text);
                script.setSelection(0);
                script.scrollTo(0,0);
                // Wait for the new height before positioning the page at the first line.
                script.postOnAnimation(()->{
                    if(isDestroyed()||!script.isShown())return;
                    scroll.scrollTo(0,Math.max(0,editor.getTop()-dp(12)));
                });
            }).show();
    }
    void generateDraft(String info){
        boolean online=info!=null;
        String item=title.getText().toString().trim();
        Offer semantic=offer();
        if(!online&&semantic.item.isEmpty()){title.setError("请填写具体商品名，例如运动鞋。人群请填在下方");title.requestFocus();return;}
        int preset=style.getSelectedItemPosition(),seconds=length.getSelectedItemPosition();
        mode(true,voice);page.requestFocus();busy(true);
        ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(page.getWindowToken(),0);
        if(online)cloud.setText("正在云端写稿…");else draft.setText("正在本机写稿…");go.setText("取消写稿");
        worker=new Thread(()->{
            try{
                String key=preset+"|"+seconds+"|"+info;
                boolean reuse=online&&lastReply!=null&&lastInput.equals(key);
                DeepSeek.Reply reply=online?(reuse?lastReply:DeepSeek.send(this,info,preset+seconds*8,null)):
                    new DeepSeek.Reply(semantic.item,Styles.local(this,preset,semantic,seconds),"");
                Render.check();
                runOnUiThread(()->{
                    if(isDestroyed()||isFinishing()||worker.isInterrupted())return;
                    if(online){lastReply=reply;lastInput=key;}
                    String note=online?"品名："+(item.isEmpty()||item.equals(reply.name)?"":item+" → ")+reply.name+"\n"+
                        (reuse?"已复用，未请求网络":reply.usage)+"\n\n":"";
                    reviewDraft(reply,online,preset,note);
                });
            }catch(Exception|LinkageError|OutOfMemoryError e){
                if(!online)android.util.Log.e("Pocket","Writer",e);
                runOnUiThread(()->Toast.makeText(this,e instanceof InterruptedException?"已取消":e instanceof IOException?e.getMessage():"本机写稿失败，可手动输入口播稿",Toast.LENGTH_LONG).show());
            }finally{
                runOnUiThread(()->{worker=null;busy(false);cloud.setText("DeepSeek · 核对并写稿");draft.setText("离线写稿 · 带货模板");if(isDestroyed()){speech.delete();monitor.delete();}});
            }
        });worker.start();
    }

    void stopSound(){
        if(player!=null){player.release();player=null;}
        preview.setText("试听");preview.setCompoundDrawables(symbol("play",green,18),null,null,null);
    }
    void style(Button b,boolean active){
        b.setAutoSizeTextTypeWithDefaults(TextView.AUTO_SIZE_TEXT_TYPE_NONE);b.setSelected(active);b.setTextSize(14);
        b.setBackground(tap(active?white:Color.TRANSPARENT,8));b.setTextColor(ink);
        b.setTypeface(Typeface.create(Typeface.DEFAULT,active?600:400,false));
        b.setElevation(active?dp(1):0);
    }
    void mode(boolean type,int sid){
        stopSound();typing=type;voice=sid;
        style(write,type);style(importMode,!type);style(high,sid==11);style(clearVoice,sid==17);
        editor.setVisibility(type?View.VISIBLE:View.GONE);uploads.setVisibility(type?View.GONE:View.VISIBLE);
        reset();
    }
    void pair(LinearLayout parent,Button a,Button b,int margin){
        LinearLayout row=new LinearLayout(this);add(parent,row,-1,dp(44),margin);
        boolean group=a==write||a==high||a==maple;
        if(group)segment(row);
        row.addView(a,new LinearLayout.LayoutParams(0,-1,1));row.addView(new Space(this),dp(group?2:8),1);
        row.addView(b,new LinearLayout.LayoutParams(0,-1,1));
    }
    void busy(boolean on){
        for(Button b:tones)b.setEnabled(!on);for(Button b:rates)b.setEnabled(!on);smart.setEnabled(!on);
        page.setKeepScreenOn(on);patch.setEnabled(!on&&restored!=null&&(isolate.isChecked()||original==cut));
        brush.setEnabled(!on&&(isolate.isChecked()||original==cut));isolate.setEnabled(!on && cut!=null && cut!=original);
        for(View v:new View[]{editPhoto,write,importMode,high,clearVoice,maple,sol,rate,script,preview,select,demo,choose,remove,draft,title,audience,facts,organize,motion,style,length,settings,cloud,inspect,subtitles,cropButton,ocrButton})v.setEnabled(!on);
        go.setBackground(tap(on?0xffcc3029:green,14));go.setText(on?"取消生成":photo==null?"生成口播视频":"生成商品视频");
    }
    void listen(double seconds){
        if(isDestroyed()||isFinishing()||!hasWindowFocus())return;
        try{
            stopSound();
            player=new android.media.MediaPlayer();
            player.setDataSource(monitor.getAbsolutePath());player.prepare();
            player.setOnCompletionListener(p->{stopSound();});
            player.setOnErrorListener((p,w,e)->{stopSound();status.setText("试听失败");return true;});
            player.start();preview.setText("停止");preview.setCompoundDrawables(null,null,null,null);
            status.setText(String.format(Locale.CHINA,"配音 %.1f 秒  ·  可直接生成视频",seconds));
        }catch(Exception e){stopSound();status.setText("无法播放配音");}
    }
    int dp(int v){return Math.round(v*getResources().getDisplayMetrics().density);}
    GradientDrawable box(int color,int radius){
        GradientDrawable bg=new GradientDrawable();bg.setColor(color);bg.setCornerRadius(dp(radius));return bg;
    }
    void add(LinearLayout l,View v,int w,int h,int top){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(w,h);
        p.topMargin=dp(top);l.addView(v,p);
    }
    TextView label(LinearLayout l,String t,int size,int color,int top){
        TextView v=new TextView(this);v.setText(t);v.setTextColor(color);v.setTextSize(size);
        if(size>=18)v.setTypeface(Typeface.DEFAULT_BOLD);
        add(l,v,-1,-2,top);return v;
    }
    Button button(String t,int color,int bg,View.OnClickListener action){
        Button b=new Button(this);b.setAllCaps(false);b.setLetterSpacing(0);b.setText(t);
        b.setTextColor(new android.content.res.ColorStateList(new int[][]{{-android.R.attr.state_enabled},{}},new int[]{0xff95959e,color}));
        b.setTextSize(15);b.setTypeface(Typeface.create(Typeface.DEFAULT,550,false));b.setPadding(dp(6),0,dp(6),0);
        b.setAutoSizeTextTypeUniformWithConfiguration(12,16,1,android.util.TypedValue.COMPLEX_UNIT_SP);
        b.setMaxLines(1);
        b.setBackground(tap(bg,13));b.setOnClickListener(action);b.setStateListAnimator(null);
        return b;
    }
    final int paper=0xfff2f2f7;
    LinearLayout tools;
    Button editPhoto;
    Drawable tap(int c,int radius){
        return new RippleDrawable(android.content.res.ColorStateList.valueOf(0x24006ad9),box(c,radius),box(white,radius));
    }
    void segment(LinearLayout row){
        row.setBackground(box(0xffe4e4eb,10));row.setPadding(dp(3),dp(3),dp(3),dp(3));
    }
    Switch toggle(){
        Switch t=new Switch(this);t.setTextSize(15);t.setShowText(false);t.setSwitchMinWidth(dp(48));
        GradientDrawable knob=box(white,16);knob.setSize(dp(26),dp(26));
        t.setThumbDrawable(knob);
        GradientDrawable track=box(white,16);track.setSize(dp(48),dp(30));track.setPadding(dp(2),dp(2),dp(2),dp(2));
        t.setTrackDrawable(track);t.setSplitTrack(false);
        t.setTrackTintList(new android.content.res.ColorStateList(new int[][]{{-android.R.attr.state_enabled},{android.R.attr.state_checked},{}},new int[]{0xffdddddf,0xff30c759,0xffd1d1d6}));
        return t;
    }
    LinearLayout panel(LinearLayout parent,int margin){
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);l.setBackground(box(white,18));
        l.setPadding(dp(14),dp(10),dp(14),dp(12));add(parent,l,-1,-2,margin);return l;
    }
    void rule(LinearLayout parent){
        View v=new View(this);v.setBackgroundColor(0xffe1e1e6);add(parent,v,-1,1,6);
    }
    Drawable symbol(String key,int color,int size){
        int side=dp(size);
        Bitmap bmp=Bitmap.createBitmap(side,side,Bitmap.Config.ARGB_8888);
        Canvas c=new Canvas(bmp);c.scale(side/24f,side/24f);
        Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);p.setColor(color);p.setStrokeWidth(1.8f);
        p.setStyle(Paint.Style.STROKE);p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeJoin(Paint.Join.ROUND);
        Path path=new Path();
        if(key.equals("gear")){
            c.drawCircle(12,12,7.6f,p);c.drawCircle(12,12,3,p);p.setStrokeWidth(3);
            for(int i=0;i<8;i++){c.drawLine(12,3,12,2,p);c.rotate(45,12,12);}
        }else if(key.equals("add")){
            c.drawRoundRect(2,4,20,20,4,4,p);c.drawCircle(7,9,1,p);
            path.moveTo(3,17);path.lineTo(9,12);path.lineTo(16,19);c.drawPath(path,p);
            p.setColor(white);p.setStyle(Paint.Style.FILL);c.drawCircle(18,7,6,p);
            p.setColor(color);c.drawCircle(18,7,5,p);p.setColor(white);p.setStrokeWidth(1.4f);
            c.drawLine(15.6f,7,20.4f,7,p);c.drawLine(18,4.6f,18,9.4f,p);
        }else if(key.equals("wave")){
            int j=0;for(int v:new int[]{3,7,10,5,8,3}){float x=2+j++*4;c.drawLine(x,12-v,x,12+v,p);}
        }else if(key.equals("next")){
            path.moveTo(9,5);path.lineTo(16,12);path.lineTo(9,19);c.drawPath(path,p);
        }else{
            path.moveTo(6,4);path.lineTo(20,12);path.lineTo(6,20);path.close();p.setStyle(Paint.Style.FILL);c.drawPath(path,p);
        }
        Drawable d=new BitmapDrawable(getResources(),bmp);d.setBounds(0,0,side,side);return d;
    }
    public void onCreate(Bundle state){
        super.onCreate(state);
        LinearLayout root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(paper);
        scroll=new ScrollView(this);scroll.setVerticalScrollBarEnabled(false);
        page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(page);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        getWindow().setNavigationBarContrastEnforced(false);
        if(Build.VERSION.SDK_INT>=30)root.post(()->{
            WindowInsetsController c=getWindow().getInsetsController();
            int mask=WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS|WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            if(c!=null)c.setSystemBarsAppearance(mask,mask);
        });
        page.setPadding(dp(16),dp(8),dp(16),dp(20));
        if(Build.VERSION.SDK_INT>=35)root.setOnApplyWindowInsetsListener((v,i)->{
            android.graphics.Insets pads=i.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
            v.setPadding(pads.left,pads.top,pads.right,pads.bottom);return WindowInsets.CONSUMED;});
        LinearLayout heading=new LinearLayout(this);heading.setGravity(Gravity.CENTER_VERTICAL);
        add(page,heading,-1,-2,0);
        TextView logo=label(heading,"带货精灵",29,ink,0);logo.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        settings=button("",green,white,v->preferences());settings.setContentDescription("设置");
        settings.setBackground(tap(white,24));settings.setPadding(dp(11),0,0,0);
        settings.setCompoundDrawables(symbol("gear",ink,22),null,null,null);add(heading,settings,dp(44),dp(44),0);
        LinearLayout hero=panel(page,13);
        LinearLayout info=new LinearLayout(this);info.setGravity(Gravity.CENTER_VERTICAL);add(hero,info,-1,dp(60),0);
        ImageView pic=new ImageView(this);
        try{byte[] jpg=Host.asset(getAssets(),"cover.jpg");pic.setImageBitmap(BitmapFactory.decodeByteArray(jpg,0,jpg.length));}
        catch(Exception e){android.util.Log.e("Pocket","cover",e);}
        pic.setBackground(box(paper,27));pic.setClipToOutline(true);pic.setScaleType(ImageView.ScaleType.CENTER_CROP);
        add(info,pic,dp(54),dp(54),0);
        LinearLayout copy=new LinearLayout(this);copy.setOrientation(LinearLayout.VERTICAL);
        copy.setPadding(dp(12),0,0,0);info.addView(copy,new LinearLayout.LayoutParams(0,-2,1));
        label(copy,"小羽",18,ink,0);
        label(copy,"离线主播  ·  1–30 秒",13,muted,2);
        ImageView wave=new ImageView(this);wave.setImageDrawable(symbol("wave",green,24));add(info,wave,dp(44),dp(44),0);wave.setScaleType(ImageView.ScaleType.CENTER);
        wave.setBackground(tap(white,22));wave.setContentDescription("前往配音设置");
        wave.setOnClickListener(v->scroll.smoothScrollTo(0,Math.max(0,write.getTop()+((View)write.getParent()).getTop()-dp(8))));
        rule(hero);
        speech=new File(getCacheDir(),"voice-"+System.nanoTime()+".wav");
        monitor=new File(getCacheDir(),speech.getName()+".preview.wav");
        productUI(hero);
        write=button("文字配音",white,green,v->mode(true,voice));
        importMode=button("音频文件",green,white,v->mode(false,voice));
        pair(page,write,importMode,14);
        editor=new LinearLayout(this);editor.setOrientation(LinearLayout.VERTICAL);add(page,editor,-1,-2,0);
        LinearLayout manuscript=panel(editor,12);
        scriptCount=label(manuscript,"口播正文",13,muted,0);
        script=new EditText(this);script.setTextSize(16);script.setTextColor(ink);script.setHint("输入中文、English 或中英混合口播稿");
        script.setGravity(Gravity.TOP);script.setPadding(0,dp(6),0,dp(4));script.setLineSpacing(dp(3),1);script.setHintTextColor(muted);script.setBackgroundColor(white);
        script.setText(EXAMPLE);
        script.setId(101);
        script.setSingleLine(false);script.setHorizontallyScrolling(false);script.setMinHeight(dp(92));
        scriptCount.setText("口播正文  ·  "+manuscriptSize(script.getText()));
        add(manuscript,script,-1,ViewGroup.LayoutParams.WRAP_CONTENT,0);
        LinearLayout mix=panel(editor,12);
        label(mix,"中文女声",15,ink,0).setTypeface(Typeface.DEFAULT_BOLD);
        high=button("高音俏皮",white,green,v->mode(true,11));
        clearVoice=button("清亮讲解",green,white,v->mode(true,17));
        pair(mix,high,clearVoice,7);
        label(mix,"美式英语女声",15,ink,12).setTypeface(Typeface.DEFAULT_BOLD);
        maple=button("Maple",white,green,v->english(0));
        sol=button("Sol",green,white,v->english(1));
        pair(mix,maple,sol,7);
        englishVoice=getPreferences(MODE_PRIVATE).getInt("englishVoice",0)==1?1:0;
        style(maple,englishVoice==0);style(sol,englishVoice==1);
        label(mix,"离线中英双语 · 按句切换声线。英文另起一句或换行，中文句内可读英文品牌。",13,muted,8);
        LinearLayout pace=new LinearLayout(this);pace.setGravity(Gravity.CENTER_VERTICAL);add(mix,pace,-1,dp(44),4);
        TextView value=label(pace,"语速  1.2×",14,ink,0);value.getLayoutParams().width=dp(93);
        rate=new SeekBar(this);rate.setMax(8);rate.setProgress(4);rate.setMin(0);
        rate.setProgressTintList(android.content.res.ColorStateList.valueOf(green));
        GradientDrawable knob=box(white,15);knob.setSize(dp(26),dp(26));knob.setStroke(dp(1),0xffc9c9d2);
        rate.setThumbTintList(null);rate.setThumb(knob);rate.setSplitTrack(false);rate.setContentDescription("配音语速");
        pace.addView(rate,new LinearLayout.LayoutParams(0,-1,1));
        rate.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onProgressChanged(SeekBar b,int p,boolean user){
                value.setText(String.format(Locale.CHINA,"语速  %.1f×",(8+p)/10f));if(user){stopSound();reset();}
            }
            public void onStartTrackingTouch(SeekBar b){}
            public void onStopTrackingTouch(SeekBar b){}
        });
        preview=button("试听配音",green,pale,v->{if(player!=null)stopSound();else start(true);});
        rule(mix);add(mix,subtitles,-1,dp(44),1);
        uploads=panel(page,12);
        uploads.setVisibility(View.GONE);
        label(uploads,"1–30 秒   ·   WAV / MP3 / M4A",13,muted,12);
        file=label(uploads,"内置示例  ·  12 秒",15,ink,12);
        file.setSingleLine();file.setEllipsize(android.text.TextUtils.TruncateAt.MIDDLE);
        LinearLayout row=new LinearLayout(this);add(uploads,row,-1,dp(46),12);
        select=button("导入音频",green,pale,v->{
            Intent it=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("audio/*").addCategory(Intent.CATEGORY_OPENABLE);
            it.putExtra(Intent.EXTRA_LOCAL_ONLY,true);startActivityForResult(it,1);
        });
        demo=button("用示例",green,white,v->{stopSound();uri=null;file.setText("内置示例  ·  12 秒");reset();});
        row.addView(select,new LinearLayout.LayoutParams(0,-1,1.25f));
        row.addView(new Space(this),dp(10),1);
        row.addView(demo,new LinearLayout.LayoutParams(0,-1,1));
        LinearLayout quality=panel(page,12);label(quality,"音质",15,ink,0).setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout soundRow=new LinearLayout(this);add(quality,soundRow,-1,dp(44),7);segment(soundRow);
        for(int i=0;i<tones.length;i++){
            final int index=i;
            tones[i]=button(VoiceAudio.MODES[i],i==tone?white:green,i==tone?green:white,v->selectTone(index));
            if(i>0)soundRow.addView(new Space(this),dp(2),1);
            soundRow.addView(tones[i],new LinearLayout.LayoutParams(0,-1,1));
        }
        label(quality,"视频帧率",15,ink,12).setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout fpsRow=new LinearLayout(this);add(quality,fpsRow,-1,dp(44),7);segment(fpsRow);
        for(int j=0;j<3;j++){
            final int fps=fpsOptions[j];
            rates[j]=button(fps+" 帧",green,white,v->{
                selectedFps=fps;
                for(int k=0;k<3;k++)style(rates[k],fpsOptions[k]==fps);
            });
            style(rates[j],fps==selectedFps);
            if(j>0)fpsRow.addView(new Space(this),dp(2),1);
            fpsRow.addView(rates[j],new LinearLayout.LayoutParams(0,-1,1));
        }
        label(quality,"25 帧省时 · 30 帧均衡 · 50 帧更流畅，导出较慢",13,muted,7);
        LinearLayout dock=new LinearLayout(this);dock.setOrientation(LinearLayout.VERTICAL);dock.setBackgroundColor(white);
        dock.setPadding(dp(16),dp(8),dp(16),dp(10));dock.setElevation(dp(5));add(root,dock,-1,-2,0);
        LinearLayout controls=new LinearLayout(this);
        preview.setText("试听");preview.setCompoundDrawables(symbol("play",green,18),null,null,null);
        preview.setPadding(dp(10),0,dp(12),0);
        controls.addView(preview,new LinearLayout.LayoutParams(0,-1,1));
        controls.addView(new Space(this),dp(10),1);
        go=button("生成口播视频",white,green,v->{if(worker!=null){worker.interrupt();go.setText("正在取消…");}else start(false);});
        go.setAutoSizeTextTypeUniformWithConfiguration(13,17,1,android.util.TypedValue.COMPLEX_UNIT_SP);go.setTypeface(Typeface.DEFAULT_BOLD);
        controls.addView(go,new LinearLayout.LayoutParams(0,-1,2.2f));
        bar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);bar.setProgressTintList(android.content.res.ColorStateList.valueOf(green));
        add(dock,bar,-1,dp(6),0);bar.setVisibility(View.GONE);
        status=label(dock,"成片保存到相册「带货精灵」",12,muted,0);status.setGravity(Gravity.CENTER);
        status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        add(dock,controls,-1,dp(50),7);
        play=button("查看成片",green,pale,v->{
            try{startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(result,"video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));}
            catch(ActivityNotFoundException e){status.setText("请到相册中打开成片");}
        });
        add(dock,play,-1,dp(44),6);play.setVisibility(View.GONE);
        script.addTextChangedListener(new android.text.TextWatcher(){
            public void afterTextChanged(android.text.Editable s){scriptCount.setText("口播正文  ·  "+manuscriptSize(s));stopSound();reset();}
            public void beforeTextChanged(CharSequence t,int s,int c,int a){}
            public void onTextChanged(CharSequence t,int s,int b,int c){}
        });
        for(int i=0;i<3;i++)style(tones[i],i==tone);
        style(write,true);style(importMode,false);style(high,true);style(clearVoice,false);
        page.setFocusableInTouchMode(true);page.requestFocus();
        // Focus on the long form can scroll the first row under the status bar.
        if(state==null)scroll.post(()->scroll.scrollTo(0,0));
    }
    void reset(){play.setVisibility(View.GONE);bar.setVisibility(View.GONE);status.setText("成片保存到相册「带货精灵」");}
    protected void onActivityResult(int req,int code,Intent data){
        super.onActivityResult(req,code,data);
        if(code!=RESULT_OK||data==null||data.getData()==null)return;
        if(req==2){
            try{setPhoto(Product.load(this,data.getData()),data.getData());}
            catch(Exception|OutOfMemoryError e){Toast.makeText(this,"无法打开图片，请换一张本地图片",Toast.LENGTH_LONG).show();}
            return;
        }
        if(req!=1)return;
        stopSound();uri=data.getData();reset();file.setText("已选择本地配音");
        try(Cursor c=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
            if(c!=null&&c.moveToFirst())file.setText(c.getString(0));
        }catch(Exception ignored){}
    }
    Uri save(File f)throws Exception{
        ContentResolver cr=getContentResolver();ContentValues values=new ContentValues();
        values.put("_display_name","带货精灵_"+System.currentTimeMillis()+".mp4");
        values.put("mime_type","video/mp4");values.put("relative_path","Movies/带货精灵");values.put("is_pending",1);
        Uri item=cr.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,values);
        if(item==null)throw new IOException("无法创建相册文件");
        try{
            try(InputStream in=new FileInputStream(f);OutputStream out=cr.openOutputStream(item)){
                byte[] b=new byte[65536];int n;
                while((n=in.read(b))>0){Render.check();out.write(b,0,n);}
            }
            values.clear();values.put("is_pending",0);
            if(cr.update(item,values,null,null)!=1)throw new IOException("相册保存失败");
            return item;
        }catch(Exception e){cr.delete(item,null,null);throw e;}
    }
    void start(boolean audition){
        stopSound();reset();
        String text=script.getText().toString().trim();
        if(typing&&photo!=null&&text.isEmpty()&&!audition){
            status.setText("请先生成口播稿，或在正文中输入文案");
            scroll.smoothScrollTo(0,details.getTop()+draft.getTop()-dp(18));return;
        }
        if(typing&&(text.length()>600||Bilingual.weight(text)>180||!text.matches("(?s).*[一-龥a-zA-Z0-9].*"))){
            script.requestFocus();script.setError("请输入有效中英文，中文最多 180 字，英文约 540 个字母，配音限 30 秒");return;
        }
        int quality=tone,exportFps=selectedFps;
        int action=selectedMotion;
        boolean cinematic=smart.isChecked();
        String subtitlesText=typing&&subtitles.isChecked()?text:"";
        String item=offer().item;
        float speed=(8+rate.getProgress())/10f;
        int en=englishVoice;
        String key=voice+"/"+en+"/"+speed+"/"+text;
        ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(script.getWindowToken(),0);
        page.requestFocus();busy(true);
        bar.setVisibility(View.VISIBLE);bar.setIndeterminate(true);bar.setProgress(0);status.setText(typing?"正在本地合成配音…":"正在读取配音…");
        worker=new Thread(()->{
            File f=new File(getCacheDir(),"render-"+System.nanoTime()+".mp4");
            long start=SystemClock.elapsedRealtime();
            try{
                Uri input=uri;
                if(typing){
                    if(!key.equals(cacheKey)||!speech.isFile()){
                        cacheKey="";
                        duration=Speech.synth(this,text,voice,en,speed,speech);
                        cacheKey=key;
                    }
                    Render.check();

                    input=Uri.fromFile(speech);
                }
                VoiceAudio source=Render.read(this,input);
                if(audition){
                    VoiceAudio processed=source.master(quality);
                    processed.save(monitor);
                    Render.check();
                    runOnUiThread(()->{bar.setVisibility(View.GONE);listen(processed.samples.length/(double)processed.rate);});
                    return;
                }
                Render.run(this,source,quality,f,new Product(this,photo,photo==null?"":item,action,subtitlesText,cinematic,typing?text:""),subtitlesText,exportFps,(n,total)->{
                    if(n%3==0||n==total)runOnUiThread(()->{
                        bar.setIndeterminate(false);bar.setMax(total);bar.setProgress(n);
                        status.setText(n==0?"正在分析声音…":n==total?"正在保存成片…":"正在生成口型   "+n+" / "+total+" 帧");
                    });
                });
                Render.check();result=save(f);
                long sec=(SystemClock.elapsedRealtime()-start)/1000;
                android.util.Log.i("Pocket","Saved "+result+" "+sec+"s");
                runOnUiThread(()->{status.setText("已保存到相册  ·  用时 "+sec+" 秒");play.setVisibility(View.VISIBLE);});
            }catch(Exception|LinkageError|OutOfMemoryError e){
                android.util.Log.e("Pocket","Render",e);
                runOnUiThread(()->{bar.setVisibility(View.GONE);status.setText(e instanceof InterruptedException?"已取消":e instanceof IOException?"生成失败，"+e.getMessage():"生成失败，请检查配音格式、内存和存储空间");});
            }finally{
                f.delete();runOnUiThread(()->{worker=null;busy(false);if(isDestroyed()){speech.delete();monitor.delete();}});
            }
        });worker.start();
    }
    double duration;
    protected void onStop(){stopSound();super.onStop();}
    protected void onDestroy(){if(worker!=null)worker.interrupt();else {speech.delete();monitor.delete();}super.onDestroy();}
}


