exec(open('upgrade.py',encoding='utf-8-sig').read().split('for p in')[0])
p='src/Product.java'
s=read(p).replace('int phase;','float phase,visibility=1;').replace('int[] pixels,int index,int total){','int[] pixels,float time,int total){\n        int index=(int)time;')
s=s.replace('void detail(int index){','void detail(float time){\n        int index=(int)time;').replace('float t=(index-l)/(float)Math.max(1,r-l);','float t=(time-l)/Math.max(1,r-l);').replace('detail(index);','detail(time);').replace('captions.draw(c,index)','captions.draw(c,time)')
s=s.replace('    void place(float','''    static float ease(float u){
        u=Math.min(1,Math.max(0,u));return u*u*(3-2*u);
    }
    float hand(int a,int axis){
        int i=(int)phase;float t=phase-i;
        int l=Math.max(0,i-1),r=Math.min(249,i+1),n=Math.min(249,i+2);
        short[] z=track[a];
        return ((1-t)*(z[2*l+axis]+2*z[2*i+axis]+z[2*r+axis])
            +t*(z[2*i+axis]+2*z[2*r+axis]+z[2*n+axis]))*.25f;
    }
    void place(float''').replace('float scale=size/','alpha*=visibility;\n        float scale=size/')
s=s.replace('        if(a==6)detail(time);','''        // Fade only the product across cuts. Never dissolve two faces together.
        int l=index,r=index;
        while(l>0&&index-l<5&&actions[l-1]==a)l--;
        while(r+1<total&&r-index<5&&actions[r+1]==a)r++;
        visibility=(l==0?1:ease((time-l)/4))*(r==total-1?1:ease((r+1-time)/4));
        if(a==6)detail(time);''')
s=s.replace('float t=(phase-p[0])/(float)(q[0]-p[0]);','float t=ease((phase-p[0])/(q[0]-p[0]));').replace('float x=track[a][phase*2],y=track[a][phase*2+1];','float x=hand(a,0),y=hand(a,1);t=ease(t)*visibility;')
s=s.replace('for(int f=end-5;f<=end+5;f++){','for(int f=end-8;f<=end+8;f++){').replace('long cost=energy+Math.abs(f-end)*2300L;', '''// Prefer a quiet interval rather than an isolated low-energy frame.
                    for(int u=f*640-960;u<f*640+960;u+=12)energy+=Math.abs((int)pcm[u]);
                    long cost=energy+Math.abs(f-end)*2600L;''')
write(p,s)
p='check/Check620.java';s=read(p)
s=s[:s.index(' VoiceAudio src=')]+s[s.index(' Bitmap shoe;'):]
s=s.replace('source.wav','speed12.wav')
s=s[:s.index(' File voiceFile')]+''' VoiceAudio voice=Render.read(ctx,Uri.fromFile(wave));
 if(a.selectedFps!=30)throw new AssertionError("default fps");
 for(int i=0;i<3;i++){
   final int option=i;
   runOnMainSync(()->a.rates[option].performClick());
   int fps=a.selectedFps;
   if(fps!=new int[]{25,30,50}[i])throw new AssertionError("selector");
   int id=Product.MIX[0];String key="shoe"+fps;
   long start=SystemClock.elapsedRealtime();
'''+s[s.index('   Product presenter='):]
s=s.replace('presenter,words,(f,n)->{}','presenter,words,fps,(f,n)->{if(f%150==0)android.util.Log.i("Check620",key+" "+f+"/"+n);}')
s=s.replace('int last=-1;', 'int last=-1;plan.append((SystemClock.elapsedRealtime()-start)+"ms ");')
write(p,s)
