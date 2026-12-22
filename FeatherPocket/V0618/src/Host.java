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
    int lastAction=-2,local;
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
    int[] draw(int index)throws Exception{
        int action=product==null?-1:product.actions[index];
        if(action==6){lastAction=6;return pixels;}
        if(action!=lastAction || (action>=0 && local>=Product.safeFrames(action))){
            if(frames!=null)frames.close();
            frames=new DataInputStream(new BufferedInputStream(assets.open(action<0?"host.bin":"action"+action+".bin")));
            lastAction=action;local=0;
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
            }
            guide.load(assets,action);
        }
        if(product!=null)product.phase=local;
        local++;
        int len=frames.readInt(),x=frames.readInt(),y=frames.readInt(),w=frames.readInt();
        int mx=frames.readInt(),my=frames.readInt();
        frames.readFully(jpeg,0,len);
        Bitmap frame=BitmapFactory.decodeByteArray(jpeg,0,len);
        frame.getPixels(pixels,0,W,0,0,W,H);
        double yaw=Math.max(-1,Math.min(1,((mx-x)/(double)w-.50)/.18));
        // Follow fast turns without retaining the previous frame's lip shape.
        double follow=product!=null&&index>0&&product.actions[index-1]!=action?1:Math.min(.9,.42+Math.abs(yaw-turn)*1.6);
        turn=local==1?yaw:turn+(yaw-turn)*follow;
        // LAB614 uses horizontal mouth center and 35% vertical placement.
        x=Math.max(0,Math.min(W-w,mx-w/2));
        y=Math.max(0,Math.min(H-w,my-Math.round(.35f*w)));
        canvas.drawBitmap(frame,new Rect(x,y,x+w,y+w),dst,filter);
        frame.recycle();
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
        int start=(index-10)*2048,lo=Math.max(0,start),hi=Math.min(features.limit()/2048*2048,start+window.length);
        if(hi>lo)features.position(lo).get(window,lo-start,hi-lo);
        try(OnnxTensor im=OnnxTensor.createTensor(env,FloatBuffer.wrap(input),new long[]{1,6,S,S});
            OnnxTensor au=OnnxTensor.createTensor(env,FloatBuffer.wrap(window),new long[]{1,40,1024})){
            Map<String,OnnxTensor> map=new HashMap<>();
            map.put("input",im);map.put("audio",au);
            try(OrtSession.Result r=visual.run(map)){
                FloatBuffer pred=((OnnxTensor)r.get(0)).getFloatBuffer();
                float rest=guide.ready?guide.rest[index]:0;
                double offset=Math.abs(turn);
                double radiusX=.37-.028*offset;
                double radiusY=.218-.018*offset;
                for(int j=0;j<w;j++)for(int i=0;i<w;i++){
                    double dx=(x+i-mx)/(radiusX*w*(1-.14*turn*Math.signum(x+i-mx))),dy=(y+j-my)/(radiusY*w);
                    // Keep the nose and philtrum on the original talking frame.
                    double upper=Math.min(1,Math.max(0,((y+j-my)/(double)w+.144)/.061));
                    double a=Math.min(1,(1-dx*dx-dy*dy)*(2.6+.6*offset));
                    a*=upper;
                    if(a<=0)continue;
                    double u=(i+.5)*152/w-4.5,v=(j+.5)*152/w-4.5;
                    if(u<0||v<0||u>=143||v>=143)continue;
                    int pos=(y+j)*W+x+i,old=pixels[pos],color=0xff000000;
                    double fx=u-(int)u,fy=v-(int)v;
                    double depth=Math.min(1,Math.max(0,(1-dx*dx-dy*dy)*2.8))*rest*upper;
                    int neutral=depth>0?guide.color(x+i-mx,y+j-my,w,turn):0;
                    for(int c=0;c<3;c++){
                        int k=c*N+(int)v*S+(int)u;
                        double p=(1-fy)*((1-fx)*pred.get(k)+fx*pred.get(k+1))
                            +fy*((1-fx)*pred.get(k+S)+fx*pred.get(k+S+1));
                        double mouth=p*255*(1-depth)+depth*((neutral>>(8*c))&255);
                        int b=(int)(a*mouth+(1-a)*((old>>(8*c))&255)+.5);
                        color|=Math.min(255,Math.max(0,b))<<(8*c);
                    }
                    pixels[pos]=color;
                }
            }
        }
        return pixels;
    }
    public void close()throws Exception{if(frames!=null)frames.close();visual.close();crop.recycle();}
}

