package cn.feather.pocket;
import android.media.*;
import android.content.*;
import android.net.Uri;
import java.io.*;
import java.nio.*;
import java.util.*;

final class Render {
    static final int RATE=16000,MAX=RATE*30;
    static final int EOS=MediaCodec.BUFFER_FLAG_END_OF_STREAM;
    interface Status { void update(int n,int total); }
    static void check() throws InterruptedException {
        if(Thread.currentThread().isInterrupted())throw new InterruptedException();
    }
    static VoiceAudio read(Context ctx,Uri uri)throws Exception{
        MediaExtractor ex=new MediaExtractor();
        MediaCodec dec=null;
        try{
            if(uri==null){
                File demo=new File(ctx.getCacheDir(),"demo.wav");
                try(FileOutputStream out=new FileOutputStream(demo)){out.write(Host.asset(ctx.getAssets(),"demo.wav"));}
                ex.setDataSource(demo.getAbsolutePath());
            }else ex.setDataSource(ctx,uri,null);
            MediaFormat fmt=null;
            for(int i=0;i<ex.getTrackCount();i++){
                if(ex.getTrackFormat(i).getString("mime").startsWith("audio/")){
                    ex.selectTrack(i);fmt=ex.getTrackFormat(i);break;
                }
            }
            if(fmt==null)throw new IOException("没有可用音轨");
            String mime=fmt.getString("mime");
            int rate=fmt.getInteger("sample-rate"),ch=fmt.getInteger("channel-count"),count=0;
            boolean raw="audio/raw".equals(mime);
            if(!raw){
                dec=MediaCodec.createDecoderByType(mime);
                dec.configure(fmt,null,null,0);dec.start();
            }
            short[] mono=new short[96000*31];
            ByteBuffer data=ByteBuffer.allocate(1024*1024);
            MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
            boolean sent=false;
            int idle=0;
            while(true){
                check();
                if(++idle>500)throw new IOException("音频解码超时");
                int idx=-1;
                if(raw){
                    data.clear();int n=ex.readSampleData(data,0);if(n<0)break;
                    data.position(0);data.limit(n);ex.advance();
                }else{
                    if(!sent){
                        int in=dec.dequeueInputBuffer(5000);
                        if(in>=0){
                            int n=ex.readSampleData(dec.getInputBuffer(in),0);
                            sent=n<0;
                            dec.queueInputBuffer(in,0,Math.max(0,n),sent?0:ex.getSampleTime(),sent?EOS:0);
                            if(!sent)ex.advance();
                        }
                    }
                    idx=dec.dequeueOutputBuffer(info,10000);
                    if(idx==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){
                        fmt=dec.getOutputFormat();rate=fmt.getInteger("sample-rate");ch=fmt.getInteger("channel-count");
                    }
                    if(idx<0)continue;
                    data=dec.getOutputBuffer(idx);
                }
                idle=0;
                if(rate<8000||rate>96000||ch<1||ch>8||(fmt.containsKey("pcm-encoding")&&fmt.getInteger("pcm-encoding")!=2))
                    throw new IOException("请改用 16 位 PCM WAV 音频");
                data.order(ByteOrder.LITTLE_ENDIAN);
                while(data.remaining()>=2*ch){
                    if(count>=rate*30+rate/10)throw new IOException("配音超过 30 秒");
                    int s=0;for(int k=0;k<ch;k++)s+=data.getShort();
                    mono[count++]=(short)(s/ch);
                }
                if(!raw){dec.releaseOutputBuffer(idx,false);if((info.flags&EOS)!=0)break;}
            }
            if(count<rate)throw new IOException("请使用至少 1 秒的配音");
            return new VoiceAudio(Arrays.copyOf(mono,Math.min(rate*30,count)),rate);
        }finally{if(dec!=null)dec.release();ex.release();}
    }
    static void fill(Image image,int[] rgb,int W,int H){
        int pad=W/72;
        Image.Plane[] p=image.getPlanes();
        ByteBuffer y=p[0].getBuffer(),u=p[1].getBuffer(),v=p[2].getBuffer();
        int ys=p[0].getRowStride(),us=p[1].getRowStride(),vs=p[2].getRowStride();
        int yp=p[0].getPixelStride(),up=p[1].getPixelStride(),vp=p[2].getPixelStride();
        for(int j=0;j<H;j++){
            int row=Math.min(H-2*pad-1,Math.max(0,j-pad))*W;
            for(int i=0;i<W;i++){
                int col=rgb[row+i],r=(col>>16)&255,g=(col>>8)&255,b=col&255;
                y.put(j*ys+i*yp,(byte)(16+((66*r+129*g+25*b+128)>>8)));
                if(((i|j)&1)==0){
                    u.put(j/2*us+i/2*up,(byte)(128+((-38*r-74*g+112*b+128)>>8)));
                    v.put(j/2*vs+i/2*vp,(byte)(128+((112*r-94*g-18*b+128)>>8)));
                }
            }
        }
    }
    static void run(Context ctx,VoiceAudio source,int mode,File file,Product product,String script,int fps,Status status)throws Exception{
        if(fps!=25&&fps!=30&&fps!=50)throw new IllegalArgumentException("fps");
        if(product==null)fps=25;
        VoiceAudio master=source.master(mode);
        int audioRate=master.rate;
        short[] sound=master.samples;
        short[] pcm=source.convert(RATE);
        int total=(pcm.length+639)/640;
        int W=product==null?432:720,H=product==null?768:1280;
        Captions titles=new Captions(product==null?script:"");
        titles.align(pcm,total);
        android.graphics.Bitmap layer=titles.lines.isEmpty()?null:android.graphics.Bitmap.createBitmap(W,756,android.graphics.Bitmap.Config.ARGB_8888);
        android.graphics.Canvas canvas=layer==null?null:new android.graphics.Canvas(layer);
        int count=(pcm.length*fps+RATE-1)/RATE;
        status.update(0,count);
        ArrayList<byte[]> packets=new ArrayList<>();
        MediaMuxer mux=new MediaMuxer(file.getPath(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        MediaCodec.BufferInfo out=new MediaCodec.BufferInfo();
        try(Host host=new Host(ctx.getAssets(),pcm,product)){
            int audio=-1,video=-1;
            for(int pass=0;pass<2;pass++){
                boolean a=pass==0;
                MediaFormat format=a?MediaFormat.createAudioFormat("audio/mp4a-latm",audioRate,1):MediaFormat.createVideoFormat("video/avc",W,H);
                format.setInteger("bitrate",a?128000:product==null?2900000:fps==50?9600000:fps==30?6800000:6000000);
                if(a)format.setInteger("aac-profile",MediaCodecInfo.CodecProfileLevel.AACObjectLC);
                else{
                    format.setInteger("frame-rate",fps);
                    format.setInteger("i-frame-interval",1);
                    format.setInteger("color-format",MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible);
                }
                MediaCodec enc=MediaCodec.createEncoderByType(format.getString("mime"));
                try{
                    enc.configure(format,null,null,MediaCodec.CONFIGURE_FLAG_ENCODE);
                    enc.start();
                    int i=0,idle=0,end=a?sound.length:count;
                    boolean sent=false;
                    while(true){
                        check();
                        if(++idle>600)throw new IOException("编码超时");
                        int in=sent?-1:enc.dequeueInputBuffer(10000);
                        if(in>=0){
                            idle=0;
                            long pts=a?i*1000000L/audioRate:i*1000000L/fps;
                            if(i==end){enc.queueInputBuffer(in,0,0,pts,EOS);sent=true;}
                            else if(a){
                                ShortBuffer b=enc.getInputBuffer(in).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer();
                                int size=Math.min(Math.min(b.remaining(),1024),end-i);
                                b.put(sound,i,size);i+=size;
                                enc.queueInputBuffer(in,0,size*2,pts,0);
                            }else{
                                Image image=enc.getInputImage(in);
                                if(image==null)throw new IOException("此设备不支持 YUV 输入");
                                float time=i*25f/fps;
                                int[] pixels=host.draw(time);
                                if(layer!=null){
                                    layer.setPixels(pixels,0,W,0,0,W,756);
                                    titles.draw(canvas,i);
                                    layer.getPixels(pixels,0,W,0,0,W,756);
                                }
                                fill(image,product==null?pixels:product.draw(pixels,time,total),W,H);
                                enc.queueInputBuffer(in,0,W*H*3/2,pts,0);
                                status.update(++i,count);
                            }
                        }
                        int k=enc.dequeueOutputBuffer(out,sent?10000:0);
                        if(k==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){
                            if(a)audio=mux.addTrack(enc.getOutputFormat());
                            else{video=mux.addTrack(enc.getOutputFormat());mux.start();}
                        }else if(k>=0){
                            idle=0;
                            if(out.size>0&&(out.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0){
                                ByteBuffer b=enc.getOutputBuffer(k);
                                if(a){byte[] bytes=new byte[out.size];b.get(bytes);packets.add(bytes);}
                                else mux.writeSampleData(video,b,out);
                            }
                            enc.releaseOutputBuffer(k,false);
                            if((out.flags&EOS)!=0)break;
                        }
                    }
                }finally{enc.release();}
            }
            // Android AAC encoders can return more than one priming packet.
            int skip=Math.max(0,packets.size()-(sound.length+1023)/1024);
            if(packets.size()<=skip)throw new IOException("音频编码失败");
            for(int j=skip;j<packets.size();j++){
                byte[] bytes=packets.get(j);
                out.set(0,bytes.length,(j-skip)*1024000000L/audioRate,MediaCodec.BUFFER_FLAG_KEY_FRAME);
                mux.writeSampleData(audio,ByteBuffer.wrap(bytes),out);
            }
            out.set(0,0,sound.length*1000000L/audioRate,EOS);
            mux.writeSampleData(audio,ByteBuffer.allocateDirect(0),out);
            mux.stop();
        }finally{mux.release();}
    }
}

