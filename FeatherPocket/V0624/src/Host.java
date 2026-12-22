package cn.feather.pocket;
import ai.onnxruntime.*;
import android.content.res.AssetManager;
import android.graphics.*;
import java.io.*;
import java.nio.*;
import java.util.*;

final class Host implements AutoCloseable {
    final int W,H;
    static final int S=144,N=S*S;
    private final OrtEnvironment env=OrtEnvironment.getEnvironment();
    private final OrtSession visual;
    private DataInputStream frames;
    final AssetManager assets;
    final Product product;
    final LipGuide guide;
    double turn;
    final double[] tint=new double[6];
    // Estimate skin differences on either cheek, outside the moving lips.
    void matchSkin(FloatBuffer pred,int mx,int my,int w,double rest,boolean fresh){
        for(int side=0;side<2;side++){
            double[] diff=new double[3];int n=0;
            for(int i=26;i<=32;i+=2)for(int j=-5;j<=10;j+=3){
                int x=Math.round(i*w*.01f)*(side==0?-1:1),y=Math.round(j*w*.01f);
                int px=mx+x,py=my+y;if(px<0||px>=W||py<0||py>=H)continue;
                int rgb=pixels[py*W+px],neutral=rest>0?guide.color(x,y,w,turn):0;
                int k=(int)Math.round(49+152.0*y/w)*S+(int)Math.round(72+152.0*x/w);
                for(int c=0;c<3;c++){
                    double val=pred.get(c*N+k)*255*(1-rest)+rest*((neutral>>(8*c))&255);
                    diff[c]+=Math.max(-20,Math.min(20,((rgb>>(8*c))&255)-val));
                }
                n++;
            }
            for(int c=0;c<3;c++){
                int t=side*3+c;
                double value=diff[c]/Math.max(1,n);
                tint[t]=fresh?value:.55*tint[t]+.45*value;
            }
        }
    }
    int lastAction=-2,begin,offset;
    final Motion motion=new Motion();
    private final FloatBuffer features;
    private final float[] input=new float[6*N], window=new float[40*1024];
    private final int[] pixels, patch=new int[N];
    private final Bitmap crop=Bitmap.createBitmap(S,S,Bitmap.Config.ARGB_8888);
    private final Canvas canvas=new Canvas(crop);
    private final Paint filter=new Paint(Paint.FILTER_BITMAP_FLAG);
    private final Rect dst=new Rect(-4,-4,148,148);
    private final byte[] jpeg=new byte[512*1024];

    static byte[] asset(AssetManager a,String name)throws IOException{
        try(InputStream s=a.open(name)){
            byte[] b=new byte[s.available()];
            new DataInputStream(s).readFully(b);
            return b;
        }
    }
    Host(AssetManager a,short[] pcm,Product product)throws Exception{
        assets=a;this.product=product;guide=new LipGuide(pcm);
        W=product==null?432:720;H=product==null?756:1260;pixels=new int[W*H];
        if(product!=null)product.plan((pcm.length+639)/640,pcm);
        float[] wave=new float[pcm.length];
        double sum=0,energy=0;
        for(int i=0;i<wave.length;i++){
            float v=pcm[i]/32768f; wave[i]=v; sum+=v; energy+=v*v;
        }
        double mean=sum/wave.length, scale=Math.sqrt(energy/wave.length-mean*mean+1e-7);
        for(int i=0;i<wave.length;i++)wave[i]=(float)((wave[i]-mean)/scale);
        try(OrtSession.SessionOptions opt=new OrtSession.SessionOptions()){
            opt.setIntraOpNumThreads(3);
            opt.setInterOpNumThreads(1);
            opt.setCPUArenaAllocator(false);
            try(OrtSession audio=env.createSession(asset(a,"feather_hubert.onnx"),opt);
                OnnxTensor t=OnnxTensor.createTensor(env,FloatBuffer.wrap(wave),new long[]{1,wave.length});
                OrtSession.Result r=audio.run(Collections.singletonMap("waveform",t))){
                features=((OnnxTensor)r.get(0)).getFloatBuffer();
            }
            visual=env.createSession(asset(a,"feathertalk_144.onnx"),opt);
        }
    }
    int[] draw(float time)throws Exception{
        int index=(int)time;
        int action=product==null?-1:product.actions[index];
        if(action==6||(product!=null&&product.studio!=null&&product.studio.hero(index))){lastAction=6;return pixels;}
        boolean fresh=action!=lastAction || (action>=0 && index-begin+offset>=Product.safeFrames(action));
        if(fresh){
            begin=index;lastAction=action;
            offset=action>=7?product.cue(index):0;
            if(action>=0)motion.open(assets,action,(int)(offset*24f/25f),product.studio!=null);
            else frames=new DataInputStream(new BufferedInputStream(assets.open("host.bin")));
            guide.load(assets,action);
        }
        Bitmap frame;
        int x,y,w,mx,my;
        if(action>=0){
            product.phase=offset+time-begin;
            frame=motion.sample(product.phase,guide.geometry);
            x=motion.x;y=motion.y;w=motion.w;mx=motion.mx;my=motion.my;
            if(product.studio!=null)product.studio.matte=motion.mask;
            product.faceX=mx*.6f;product.faceY=my*.6f;product.faceWidth=w*.6f;
        }else{
            int len=frames.readInt();x=frames.readInt();y=frames.readInt();w=frames.readInt();
            mx=frames.readInt();my=frames.readInt();frames.readFully(jpeg,0,len);
            frame=BitmapFactory.decodeByteArray(jpeg,0,len);
        }
        frame.getPixels(pixels,0,W,0,0,W,H);
        double yaw=Math.max(-1,Math.min(1,((mx-x)/(double)w-.50)/.18));
        // Follow fast turns without retaining the previous frame's lip shape.
        double follow=product!=null&&index>0&&product.actions[index-1]!=action?1:Math.min(.9,.42+Math.abs(yaw-turn)*1.6);
        turn=fresh?yaw:turn+(yaw-turn)*follow;
        // LAB614 uses horizontal mouth center and 35% vertical placement.
        x=Math.max(0,Math.min(W-w,mx-w/2));
        y=Math.max(0,Math.min(H-w,my-Math.round(.35f*w)));
        canvas.drawBitmap(frame,new Rect(x,y,x+w,y+w),dst,filter);
        if(action<0)frame.recycle();
        crop.getPixels(patch,0,S,0,0,S,S);
        for(int i=0;i<N;i++){
            int u=i%S,v=i/S;
            boolean mask=u>=4&&u<139&&v>=4&&v<134;
            for(int c=0;c<3;c++){
                int k=i+c*N;
                input[k]=((patch[i]>>(8*c))&255)/255f;
                input[k+3*N]=mask?0:input[k];
            }
        }
        Arrays.fill(window,0);
        // HuBERT emits one vector every 20 ms. Sample on the export clock.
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
        try(OnnxTensor im=OnnxTensor.createTensor(env,FloatBuffer.wrap(input),new long[]{1,6,S,S});
            OnnxTensor au=OnnxTensor.createTensor(env,FloatBuffer.wrap(window),new long[]{1,40,1024})){
            Map<String,OnnxTensor> map=new HashMap<>();
            map.put("input",im);map.put("audio",au);
            try(OrtSession.Result r=visual.run(map)){
                FloatBuffer pred=((OnnxTensor)r.get(0)).getFloatBuffer();
                float rest=guide.ready?guide.rest[index]:0;
                if(guide.ready&&index+1<guide.rest.length)rest+=(guide.rest[index+1]-rest)*(time-index);
                int g=0;
                if(action>=0)guide.pose(motion.pose[0]);
                double angle=action<0?0:motion.pose[g],cos=Math.cos(angle),sin=Math.sin(angle);
                double left=action<0?.35:Math.max(.198,Math.min(.374,motion.pose[g+1]+.141));
                double right=action<0?.35:Math.max(.198,Math.min(.374,motion.pose[g+2]+.141));
                double nose=action<0?.145:Math.max(.119,Math.min(.166,motion.pose[g+3]-.009));
                matchSkin(pred,mx,my,w,rest,fresh);
                for(int j=0;j<w;j++)for(int i=0;i<w;i++){
                    double rx=(x+i-mx)/(double)w,ry=(y+j-my)/(double)w;
                    double xx=rx*cos+ry*sin,yy=ry*cos-rx*sin;
                    double dx=xx/(xx<0?left:right),dy=yy/.211;
                    double upper=Math.min(1,Math.max(0,(yy+nose)/.058));
                    double a=Math.min(1,Math.max(0,(1-dx*dx-dy*dy)*1.87));
                    a=a*a*(3-2*a)*upper*upper*(3-2*upper);
                    double mix=Math.max(0,Math.min(1,.5+xx*1.7));
                    if(a<=0)continue;
                    double u=(i+.5)*152/w-4.5,v=(j+.5)*152/w-4.5;
                    if(u<0||v<0||u>=143||v>=143)continue;
                    int pos=(y+j)*W+x+i,old=pixels[pos],color=0xff000000;
                    double fx=u-(int)u,fy=v-(int)v;
                    double depth=rest;
                    int neutral=depth>0?guide.color(x+i-mx,y+j-my,w,turn):0;
                    for(int c=0;c<3;c++){
                        int k=c*N+(int)v*S+(int)u;
                        double p=(1-fy)*((1-fx)*pred.get(k)+fx*pred.get(k+1))
                            +fy*((1-fx)*pred.get(k+S)+fx*pred.get(k+S+1));
                        double mouth=p*255*(1-depth)+depth*((neutral>>(8*c))&255);
                        mouth+=(tint[c]*(1-mix)+tint[c+3]*mix)*(.65+.35*(1-a));
                        int b=(int)(a*mouth+(1-a)*((old>>(8*c))&255)+.5);
                        color|=Math.min(255,Math.max(0,b))<<(8*c);
                    }
                    pixels[pos]=color;
                }
            }
        }
        return pixels;
    }
    public void close()throws Exception{motion.close();if(frames!=null)frames.close();visual.close();crop.recycle();}
}

