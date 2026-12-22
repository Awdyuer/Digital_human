from pathlib import Path
def read(p):return Path(p).read_text(encoding='utf-8-sig')
def write(p,s):Path(p).write_text(s,encoding='utf8')
for p in ['AndroidManifest.xml','check/AndroidManifest.xml','build.ps1','buildCheck.ps1','src/Main.java','check/Check620.java']:
 s=read(p).replace('0.6.19','0.6.20').replace('619','620').replace('versionCode="79"','versionCode="80"').replace('src/Host.java','src/Host.java src/Motion.java')
 write(p,s)
p='src/Main.java'
s=read(p).replace('int tone=1;', '''int tone=1;
    final Button[] rates=new Button[3];
    final int[] fpsOptions={25,30,50};
    int selectedFps=30;''').replace('for(Button b:tones)b.setEnabled(!on);','for(Button b:tones)b.setEnabled(!on);for(Button b:rates)b.setEnabled(!on);')
s=s.replace('        LinearLayout dock=new', '''        label(quality,"视频帧率",15,ink,12).setTypeface(Typeface.DEFAULT_BOLD);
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
        LinearLayout dock=new''').replace('int quality=tone;','int quality=tone,exportFps=selectedFps;').replace('),subtitlesText,(n,total)->', '),subtitlesText,exportFps,(n,total)->')
write(p,s)
p='src/Host.java';s=read(p).replace('int lastAction=-2,local;', '''int lastAction=-2,begin,offset;
    final Motion motion=new Motion();''')
i=s.index('    int[] draw(');j=s.index('        frame.getPixels',i)
s=s[:i]+'''    int[] draw(float time)throws Exception{
        int index=(int)time;
        int action=product==null?-1:product.actions[index];
        if(action==6){lastAction=6;return pixels;}
        boolean fresh=action!=lastAction || (action>=0 && index-begin+offset>=Product.safeFrames(action));
        if(fresh){
            begin=index;lastAction=action;
            offset=action>=7?product.cue(index):0;
            if(action>=0)motion.open(assets,action,(int)(offset*24f/25f));
            else frames=new DataInputStream(new BufferedInputStream(assets.open("host.bin")));
            guide.load(assets,action);
        }
        Bitmap frame;
        int x,y,w,mx,my;
        if(action>=0){
            product.phase=offset+time-begin;
            frame=motion.sample(product.phase,guide.geometry);
            x=motion.x;y=motion.y;w=motion.w;mx=motion.mx;my=motion.my;
        }else{
            int len=frames.readInt();x=frames.readInt();y=frames.readInt();w=frames.readInt();
            mx=frames.readInt();my=frames.readInt();frames.readFully(jpeg,0,len);
            frame=BitmapFactory.decodeByteArray(jpeg,0,len);
        }
'''+s[j:]
s=s.replace('        frame.recycle();','        if(action<0)frame.recycle();')
i=s.index('        int start=(index-10)');j=s.index('        try(OnnxTensor',i)
s=s[:i]+'''        // HuBERT emits one vector every 20 ms. Sample on the export clock.
        float audioPos=time*2;
        int start=((int)audioPos-20)*1024,limit=features.limit()/1024*1024;
        float uAudio=audioPos-(int)audioPos;
        int lo=Math.max(0,start),hi=Math.min(limit,start+window.length);
        if(hi>lo)features.position(lo).get(window,lo-start,hi-lo);
        if(uAudio>0)for(int k=0;k<window.length;k++){
            int next=start+k+1024;
            float v=next<0||next>=limit?0:features.get(next);
            window[k]+=(v-window[k])*uAudio;
        }
'''+s[j:]
s=s.replace('float rest=guide.ready?guide.rest[index]:0;', '''float rest=guide.ready?guide.rest[index]:0;
                if(guide.ready&&index+1<guide.rest.length)rest+=(guide.rest[index+1]-rest)*(time-index);''')
s=s.replace('int g=action<0?0:4*(local-1);','int g=0;').replace('guide.pose(local-1)','guide.pose(motion.pose[0])').replace('guide.geometry[g','motion.pose[g')
s=s.replace('if(frames!=null)frames.close();visual.close()', 'motion.close();if(frames!=null)frames.close();visual.close()')
write(p,s)
p='src/LipGuide.java';s=read(p).replace('void pose(int frame)','void pose(float angle)').replace('geometry[4*frame]-refRoll','angle-refRoll').replace('int at=action<0||action>=7?0:neutral[action];','int at=action<0||action>=7?0:neutral[action];\n        at-=(at+12)/25;')
write(p,s)
p='src/Render.java';s=read(p).replace('String script,Status status)throws Exception{','''String script,int fps,Status status)throws Exception{
        if(fps!=25&&fps!=30&&fps!=50)throw new IllegalArgumentException("fps");
        if(product==null)fps=25;''')
s=s.replace('status.update(0,total);','int count=(pcm.length*fps+RATE-1)/RATE;\n        status.update(0,count);').replace('2900000:6000000','2900000:fps==50?9600000:fps==30?6800000:6000000').replace('"frame-rate",25','"frame-rate",fps').replace('end=a?sound.length:total','end=a?sound.length:count').replace('i*40000L','i*1000000L/fps').replace('int[] pixels=host.draw(i);','float time=i*25f/fps;\n                                int[] pixels=host.draw(time);').replace('product.draw(pixels,i,total)','product.draw(pixels,time,total)').replace('status.update(++i,total)','status.update(++i,count)')
write(p,s)
p='src/Captions.java';write(p,read(p).replace('Canvas canvas,int frame','Canvas canvas,float frame'))
