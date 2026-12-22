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
    final int ink=0xff182f2b,muted=0xff526961,green=0xff136455,pale=0xffdef0e8,white=Color.WHITE;
    LinearLayout page; TextView file,status; Button select,go,play,demo;
    ProgressBar bar; Uri uri,result; Thread worker;
    EditText script;
    TextView scriptCount;
    ScrollView scroll;
    Button high,clearVoice,preview,write,importMode;
    LinearLayout editor,uploads;
    SeekBar rate;
    boolean typing=true;
    int voice=11;
    android.media.MediaPlayer player;
    String cacheKey="";
    File speech,monitor;
    int tone=1;
    final Button[] tones=new Button[3];
    void selectTone(int index){
        stopSound();tone=index;
        for(int i=0;i<tones.length;i++)style(tones[i],i==index);
        reset();
    }
    static final String EXAMPLE="大家好，今天我们用一个小纸盒，演示拿到包装以后怎么检查。先看外盒，上下左右转一圈。再试试盒盖好不好打开。";
    Bitmap photo,original,cut,sourcePage,restored;
    CheckBox patch;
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
    CheckBox isolate;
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
    CheckBox subtitles;
    Button inspect,organize;
    DeepSeek.Reply analysis;
    String analyzedTitle="";
    void preferences(){
        new AlertDialog.Builder(this).setTitle("云端服务 · 可选")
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
    Spinner motion,style,length;
    EditText field(String hint,int limit){
        EditText v=new EditText(this);
        v.setTextSize(15);v.setTextColor(ink);v.setHint(hint);v.setSingleLine();
        v.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(limit)});
        v.setPadding(dp(12),0,dp(12),0);v.setBackground(box(white,12));
        add(details,v,-1,dp(48),8);return v;
    }
    void productUI(){
        choose=button("＋  选择商品图片",green,pale,v->{
            stopSound();
            startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*")
                .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_LOCAL_ONLY,true),2);
        });
        add(page,choose,-1,dp(46),12);
        details=new LinearLayout(this);details.setOrientation(LinearLayout.VERTICAL);
        add(page,details,-1,-2,0);details.setVisibility(View.GONE);
        LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);add(details,row,-1,dp(98),8);
        thumb=new ImageView(this);thumb.setBackground(box(white,12));thumb.setScaleType(ImageView.ScaleType.FIT_CENTER);
        thumb.setContentDescription("查看商品抠图大图");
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
        label(actions,"主播动作",13,muted,0);
        motion=new Spinner(this);
        ArrayAdapter<String> adapter=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,Product.NAMES);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        motion.setAdapter(adapter);motion.setSelection(6);add(actions,motion,-1,dp(44),0);
        motion.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> p,View v,int i,long id){reset();}
            public void onNothingSelected(AdapterView<?> p){}
        });
        remove=button("移除商品",muted,white,v->setPhoto(null));remove.setTextSize(13);remove.setPadding(0,0,0,0);
        add(actions,remove,-1,dp(34),0);
        cropButton=button("手动框选",green,pale,v->cropDialog());
        ocrButton=button("识别文字",green,white,v->ocrDialog());
        pair(details,cropButton,ocrButton,8);
        isolate=new CheckBox(this);isolate.setText("自动抠图");isolate.setTextColor(ink);add(details,isolate,-1,dp(40),2);
        patch=new CheckBox(this);patch.setText("使用修复图");patch.setTextColor(ink);
        brush=button("涂抹修复",green,pale,v->brushDialog());
        LinearLayout fixRow=new LinearLayout(this);add(details,fixRow,-1,dp(44),2);
        fixRow.addView(patch,new LinearLayout.LayoutParams(0,-1,1));
        fixRow.addView(brush,new LinearLayout.LayoutParams(0,-1,1));
        repairStatus=label(details,"",12,muted,4);
        isolate.setOnCheckedChangeListener((v,on)->displayProduct());
        patch.setOnCheckedChangeListener((v,on)->displayProduct());
        recognition=label(details,"",13,muted,2);
        inspect=button("千问视觉 · 看图识货",green,pale,v->visualPrompt());
        add(details,inspect,-1,dp(44),5);
        label(details,"商品名称 · 显示在视频中",13,muted,10);
        title=field("如运动鞋、椅套",40);
        label(details,"目标人群 · 可修改建议",13,muted,8);
        audience=field("如通勤族、跑步爱好者",28);
        label(details,"商品卖点 · 请核对后使用",13,muted,8);
        facts=field("如红色鞋面、白色鞋底",80);
        organize=button("本机整理品名、人群和卖点",green,pale,v->{
            Offer o=offer();
            if(o.item.isEmpty()){title.setError("仅识别到人群或特点，请补充具体商品");return;}
            fillOffer(o);
        });
        add(details,organize,-1,dp(42),8);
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
        label(details,"口播风格 · 本机和云端通用",13,muted,10);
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
        subtitles=new CheckBox(this);subtitles.setText("动态字幕（文字配音）");subtitles.setChecked(true);
        subtitles.setTextColor(ink);subtitles.setOnCheckedChangeListener((v,on)->reset());

        label(details,"结合识别结果和补充资料写稿，请核对后采用。",12,muted,5);
    }
    void setPhoto(Bitmap next){
        stopSound();reset();
        if(next!=null)motion.setSelection(6);
        if(photo==null && next!=null && script.getText().toString().equals(EXAMPLE))script.setText("");
        if(photo!=null){title.setText("");facts.setText("");audience.setText("");}
        shop=null;sourcePage=original=photo=next;cut=restored=null;patch.setChecked(false);repairStatus.setText("");isolate.setChecked(false);thumb.setImageBitmap(next);

        details.setVisibility(next==null?View.GONE:View.VISIBLE);
        choose.setText(next==null?"＋  选择商品图片":"更换商品图片");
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
                if(detected==null&&page.screen&&manual==null&&page.region!=null&&(v.cut==selected||v.cut.getHeight()<selected.getHeight()*.48)){
                    Render.check();
                    Bitmap retry=Focus.retry(this,selected);
                    if(retry!=null&&retry.getHeight()>=selected.getHeight()*.48&&(v.cut==selected||retry.getHeight()>v.cut.getHeight()))v.cut=retry;
                }
                Render.check();
                try{page.overlays.enhance(this,v.cut,selected);}catch(RuntimeException|OutOfMemoryError err){page.overlays.report="修复跳过，保留抠图";}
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
                recognition.setText((manual!=null?"手动选区":page.region!=null?"已定位截图商品":"已分析全图")+
                    (cut==raw?" · 保留原图":" · 已抠图")+" · "+(cancelled?"已取消":title.length()==0?"品名不确定，请填写":page.evidence.isEmpty()?"图片推测，请核对":page.evidence+"，请核对")+
                    (page.visual.isEmpty()?"":"\n图像候选："+page.visual)+
                    ("椅套".equals(v.name)?" · 整椅展示，标题指向椅套，请核对规格":"")+
                    (manual==null?page.note:""));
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
        preview.setText("试听配音");
    }
    void style(Button b,boolean active){
        b.setBackground(box(active?green:white,14));b.setTextColor(active?white:green);
    }
    void mode(boolean type,int sid){
        stopSound();typing=type;voice=sid;
        style(write,type);style(importMode,!type);style(high,sid==11);style(clearVoice,sid==17);
        editor.setVisibility(type?View.VISIBLE:View.GONE);uploads.setVisibility(type?View.GONE:View.VISIBLE);
        reset();
    }
    void pair(LinearLayout parent,Button a,Button b,int margin){
        LinearLayout row=new LinearLayout(this);add(parent,row,-1,dp(44),margin);
        row.addView(a,new LinearLayout.LayoutParams(0,-1,1));row.addView(new Space(this),dp(8),1);
        row.addView(b,new LinearLayout.LayoutParams(0,-1,1));
    }
    void busy(boolean on){
        for(Button b:tones)b.setEnabled(!on);
        page.setKeepScreenOn(on);patch.setEnabled(!on&&restored!=null&&(isolate.isChecked()||original==cut));
        brush.setEnabled(!on&&(isolate.isChecked()||original==cut));isolate.setEnabled(!on && cut!=null && cut!=original);
        for(View v:new View[]{write,importMode,high,clearVoice,rate,script,preview,select,demo,choose,remove,draft,title,audience,facts,organize,motion,style,length,settings,cloud,inspect,subtitles,cropButton,ocrButton})v.setEnabled(!on);
        go.setText(on?"取消生成":photo==null?"生成口播视频":"生成商品视频");
    }
    void listen(double seconds){
        if(isDestroyed()||isFinishing()||!hasWindowFocus())return;
        try{
            stopSound();
            player=new android.media.MediaPlayer();
            player.setDataSource(monitor.getAbsolutePath());player.prepare();
            player.setOnCompletionListener(p->{stopSound();});
            player.setOnErrorListener((p,w,e)->{stopSound();status.setText("试听失败");return true;});
            player.start();preview.setText("停止试听");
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
        Button b=new Button(this);b.setText(t);b.setTextColor(color);b.setTextSize(16);
        b.setTypeface(Typeface.DEFAULT_BOLD);b.setBackground(box(bg,16));b.setOnClickListener(action);
        b.setStateListAnimator(null);return b;
    }
    public void onCreate(Bundle state){
        super.onCreate(state);
        scroll=new ScrollView(this);scroll.setBackgroundColor(0xfff5f7f3);
        page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(page);setContentView(scroll);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        page.setPadding(dp(20),dp(14),dp(20),dp(30));
        if(Build.VERSION.SDK_INT>=35)scroll.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(0,i.getSystemWindowInsetTop(),0,i.getSystemWindowInsetBottom());return i;});
        LinearLayout heading=new LinearLayout(this);heading.setGravity(Gravity.CENTER_VERTICAL);
        add(page,heading,-1,dp(46),0);
        ImageView brand=new ImageView(this);
        brand.setImageDrawable(getApplicationInfo().loadIcon(getPackageManager()));
        add(heading,brand,dp(38),dp(38),0);
        heading.addView(new Space(this),dp(9),1);
        TextView logo=label(heading,getString(getApplicationInfo().labelRes),24,ink,0);logo.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        settings=button("设置",green,pale,v->preferences());add(heading,settings,dp(82),dp(42),0);
        LinearLayout hero=new LinearLayout(this);hero.setBackground(box(ink,22));hero.setClipToOutline(true);
        hero.setGravity(Gravity.CENTER_VERTICAL);add(page,hero,-1,dp(116),10);
        ImageView pic=new ImageView(this);
        try{byte[] jpg=Host.asset(getAssets(),"cover.jpg");pic.setImageBitmap(BitmapFactory.decodeByteArray(jpg,0,jpg.length));}
        catch(Exception e){android.util.Log.e("Pocket","cover",e);}
        pic.setScaleType(ImageView.ScaleType.CENTER_CROP);add(hero,pic,dp(92),-1,0);
        LinearLayout copy=new LinearLayout(this);copy.setOrientation(LinearLayout.VERTICAL);
        copy.setPadding(dp(17),0,dp(6),0);add(hero,copy,-1,-2,0);
        label(copy,"●  离线创作",12,0xffcafa9f,0);
        label(copy,"小羽  ·  商品讲解",18,white,6);
        label(copy,"商品 720p  /  1–30 秒",12,0xffbed3ca,6);
        speech=new File(getCacheDir(),"voice-"+System.nanoTime()+".wav");
        monitor=new File(getCacheDir(),speech.getName()+".preview.wav");
        productUI();
        write=button("文字配音",white,green,v->mode(true,voice));
        importMode=button("音频文件",green,white,v->mode(false,voice));
        pair(page,write,importMode,14);
        editor=new LinearLayout(this);editor.setOrientation(LinearLayout.VERTICAL);add(page,editor,-1,-2,0);
        scriptCount=label(editor,"口播正文",13,muted,10);
        script=new EditText(this);script.setTextSize(16);script.setTextColor(ink);script.setHint("在这里输入或粘贴中文口播稿");
        script.setGravity(Gravity.TOP);script.setPadding(dp(12),dp(10),dp(12),dp(10));script.setBackground(box(white,14));
        script.setText(EXAMPLE);
        script.setId(101);
        script.setSingleLine(false);script.setHorizontallyScrolling(false);script.setMinHeight(dp(112));
        scriptCount.setText("口播正文  ·  "+manuscriptSize(script.getText()));
        add(editor,script,-1,ViewGroup.LayoutParams.WRAP_CONTENT,4);
        high=button("高音俏皮",white,green,v->mode(true,11));
        clearVoice=button("清亮讲解",green,white,v->mode(true,17));
        pair(editor,high,clearVoice,12);
        LinearLayout pace=new LinearLayout(this);pace.setGravity(Gravity.CENTER_VERTICAL);add(editor,pace,-1,dp(44),4);
        TextView value=label(pace,"语速  1.4×",14,ink,0);value.getLayoutParams().width=dp(93);
        rate=new SeekBar(this);rate.setMax(8);rate.setProgress(6);rate.setMin(0);
        rate.setProgressTintList(android.content.res.ColorStateList.valueOf(green));
        rate.setThumbTintList(android.content.res.ColorStateList.valueOf(green));
        pace.addView(rate,new LinearLayout.LayoutParams(0,-1,1));
        rate.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onProgressChanged(SeekBar b,int p,boolean user){
                value.setText(String.format(Locale.CHINA,"语速  %.1f×",(8+p)/10f));if(user){stopSound();reset();}
            }
            public void onStartTrackingTouch(SeekBar b){}
            public void onStopTrackingTouch(SeekBar b){}
        });
        preview=button("试听配音",green,pale,v->{if(player!=null)stopSound();else start(true);});
        add(editor,subtitles,-1,dp(42),4);
        uploads=new LinearLayout(this);uploads.setOrientation(LinearLayout.VERTICAL);add(page,uploads,-1,-2,0);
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
        label(page,"音质  ·  试听与成片共用",14,muted,10);
        LinearLayout soundRow=new LinearLayout(this);add(page,soundRow,-1,dp(44),6);
        for(int i=0;i<tones.length;i++){
            final int index=i;
            tones[i]=button(VoiceAudio.MODES[i],i==tone?white:green,i==tone?green:white,v->selectTone(index));
            if(i>0)soundRow.addView(new Space(this),dp(6),1);
            soundRow.addView(tones[i],new LinearLayout.LayoutParams(0,-1,1));
        }
        add(page,preview,-1,dp(44),10);
        go=button("生成口播视频",white,green,v->{if(worker!=null){worker.interrupt();go.setText("正在取消…");}else start(false);});
        add(page,go,-1,dp(52),10);
        bar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);bar.setProgressTintList(android.content.res.ColorStateList.valueOf(green));
        add(page,bar,-1,dp(8),12);bar.setVisibility(View.GONE);
        status=label(page,"成片将保存至相册的「带货精灵」文件夹",13,muted,10);
        play=button("查看成片",green,pale,v->{
            try{startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(result,"video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));}
            catch(ActivityNotFoundException e){status.setText("请到相册中打开成片");}
        });
        add(page,play,-1,dp(46),10);play.setVisibility(View.GONE);
        script.addTextChangedListener(new android.text.TextWatcher(){
            public void afterTextChanged(android.text.Editable s){scriptCount.setText("口播正文  ·  "+manuscriptSize(s));stopSound();reset();}
            public void beforeTextChanged(CharSequence t,int s,int c,int a){}
            public void onTextChanged(CharSequence t,int s,int b,int c){}
        });
        page.setFocusableInTouchMode(true);page.requestFocus();
        // Focus on the long form can scroll the first row under the status bar.
        if(state==null)scroll.post(()->scroll.scrollTo(0,0));
    }
    void reset(){play.setVisibility(View.GONE);bar.setVisibility(View.GONE);status.setText("成片将保存至相册的「带货精灵」文件夹");}
    protected void onActivityResult(int req,int code,Intent data){
        super.onActivityResult(req,code,data);
        if(code!=RESULT_OK||data==null||data.getData()==null)return;
        if(req==2){
            try{setPhoto(Product.load(this,data.getData()));}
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
        if(typing&&(text.length()>180||!text.matches("(?s).*[一-龥a-zA-Z0-9].*"))){
            script.setError("请输入有效的中文短文，最多 180 个字符");return;
        }
        int quality=tone;
        int action=motion.getSelectedItemPosition();
        String subtitlesText=typing&&subtitles.isChecked()?text:"";
        String item=offer().item;
        float speed=(8+rate.getProgress())/10f;
        String key=voice+"/"+speed+"/"+text;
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
                        duration=Speech.synth(this,text,voice,speed,speech);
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
                Render.run(this,source,quality,f,photo==null?null:new Product(this,photo,item,action,subtitlesText),subtitlesText,(n,total)->{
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

