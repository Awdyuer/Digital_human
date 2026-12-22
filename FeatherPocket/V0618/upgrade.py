from pathlib import Path
def read(name):return Path('../V0617/src/'+name+'.java').read_text(encoding='utf8')
def save(name):Path('src/'+name+'.java').write_text(s,encoding='utf8')
def section(a,b,t):
 global s
 i=s.index(a);s=s[:i]+t+s[s.index(b,i):]
def rep(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b)
s=read('Product')
section('    static final String[] NAMES','    final Bitmap photo','''    // Selection 6 is the default mix. In a frame plan, 6 means a detail insert.
    static final String[] NAMES={"挥手开场","左托展示","强调卖点","双掌托底","点赞推荐","下方引导","自然讲解",
        "右站左展","左站右展","轻移迎宾","侧身回眸","挑眉开场","掌心讲解","前倾下扫","向前递掌","双手框景","舒展收尾","交替比较","低位展示",
        "左右展示","近景推荐","卖点拆解","活力开场","下单引导"};
    static final int[] MIX={6,19,20,21,22,23};
    static final int[][] TAKES={
        {9,14,12,7,18,16},{7,8,17,3,15,10},{11,14,15,12,18,16},
        {12,17,2,18,8,15},{0,11,9,14,7,4},{14,13,8,12,16,5}};
    static int mixIndex(int id){
        for(int i=0;i<MIX.length;i++)if(MIX[i]==id)return i;
        return -1;
    }
    // For short speech, cue the gesture instead of replaying its idle lead-in.
    int cue(int at){
        int a=actions[at],end=at;
        while(end<actions.length&&actions[end]==a)end++;
        int[] starts={0,0,0,0,0,0,0,14,12,0,10,12,34,20,12,112,76,21,69};
        return Math.max(0,Math.min(starts[a],safeFrames(a)-(end-at)));
    }
''')
rep('photo=b;analyzeShape();contact=baseCenter(b);','photo=b;if(b!=null)analyzeShape();contact=b==null?0:baseCenter(b);')
section('        // Action 6','    static int safeFrames','''        int mix=mixIndex(motion);
        if(mix<0){
            int pos=0,safe=safeFrames(motion);
            while(pos<total){
                int show=Math.min(total-pos,safe);
                if(total-pos>show&&total-pos-show<25)show-=25-(total-pos-show);
                java.util.Arrays.fill(actions,pos,pos+show,motion);pos+=show;
                if(pos<total&&photo!=null){
                    int gap=Math.min(36,(total-pos)/2);
                    if(total-pos-gap<20)gap=total-pos;
                    java.util.Arrays.fill(actions,pos,pos+gap,6);pos+=gap;
                }
            }
            return;
        }
        int[] sequence=TAKES[mix];
        int shots=total<100?1:total<200?2:total<300?3:total<425?4:total<550?5:6;
        int detail=photo!=null&&total>=180?Math.min(44,total/7):0;
        int insert=(shots+1)/2;
        int pos=0;
        for(int i=0;i<shots;i++){
            if(i==insert&&detail>0){
                java.util.Arrays.fill(actions,pos,pos+detail,6);pos+=detail;
            }
            int slot=i==shots-1&&shots>2?5:i;
            int a=sequence[slot];
            int end=(total-detail)*(i+1)/shots+(i>=insert?detail:0);
            if(i+1<shots){
                long best=Long.MAX_VALUE;int split=end;
                for(int f=end-5;f<=end+5;f++){
                    long energy=0;
                    for(int u=f*640-320;u<f*640+320;u+=4)energy+=Math.abs((int)pcm[u]);
                    long cost=energy+Math.abs(f-end)*2300L;
                    if(cost<best){best=cost;split=f;}
                }
                end=split;
            }
            // If a short thumbs-up take would overrun, hold the preceding pose longer.
            if(i+2==shots&&sequence[5]==4&&shots>2)end=Math.max(end,total-safeFrames(4));
            java.util.Arrays.fill(actions,pos,end,a);pos=end;
        }
    }
''')
rep('return action==1?72:', 'return action>=7?250:action==1?72:')
rep('if(a==1||a==3){','''if(photo==null){
                // Presenter-only: keep all gestures, omit the overlay and product cutaways.
            }else if(a>=7){
                if(a==7||a==8){
                    float t=Math.min(1,Math.max(0,(phase-14)/30f));t=t*t*(3-2*t);
                    float x=a==7?85:344;
                    float y=a==7?199+55*t:202+103*Math.min(1,Math.max(0,(phase-35)/50f));
                    place(x,y,116,1);
                }else if(a==9||a==10)place(352,300,126,1);
                else if(a==14)place(322,420,124,1);
                else if(a==15||a==16||a==17||a==18)place(216,a==18?490:458,131,1);
                else place(a==13?342:82,370,116,1);
            }else if(a==1||a==3){''')
rep('            if(!name.isEmpty()){','            if(photo!=null&&!name.isEmpty()){')
save('Product')
s=read('Host')
rep('action>=0 && local>=250','action>=0 && local>=Product.safeFrames(action)')
rep('            lastAction=action;local=0;', '''            lastAction=action;local=0;
            if(action>=7){
                int offset=product.cue(index);
                for(int j=0;j<offset;j++){
                    int bytes=frames.readInt()+20;
                    while(bytes>0){
                        int n=frames.skipBytes(bytes);
                        if(n<=0)throw new EOFException();
                        bytes-=n;
                    }
                }
                local=offset;
            }''')
rep('double follow=Math.min','double follow=product!=null&&index>0&&product.actions[index-1]!=action?1:Math.min')
save('Host')
s=read('LipGuide')
rep('action<0?0:neutral[action]','action<0||action>=7?0:neutral[action]')
rep('assets.open(action<0?', 'assets.open(action>=7?"rest"+action+".bin":action<0?')
save('LipGuide')
s=read('Main')
rep('V0.6.17','V0.6.18')
rep('    Spinner motion,style,length;', '''    Spinner style,length;
    Button motion;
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
    }''')
rep('        add(hero,choose','''        motion=button("",green,white,v->actionMenu());
        motion.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);motion.setPadding(0,0,0,0);
        motion.setCompoundDrawables(symbol("play",green,25),null,symbol("next",0xff9999a4,16),null);
        motion.setCompoundDrawablePadding(dp(10));updateMotion(6);
        add(hero,motion,-1,dp(44),3);rule(hero);
        add(hero,choose''')
section('        label(actions,"主播动作"','        remove=button','''        label(actions,"商品预览",16,ink,0).setTypeface(Typeface.DEFAULT_BOLD);
        label(actions,"点图片查看大图",13,muted,3);
''')
rep('        if(next!=null)motion.setSelection(6);','')
rep('int action=motion.getSelectedItemPosition();','int action=selectedMotion;')
rep('photo==null?null:new Product(this,photo,item,action,subtitlesText)','new Product(this,photo,photo==null?"":item,action,subtitlesText)')
save('Main')
