package cn.feather.pocket;

import java.io.*;
import java.nio.*;

final class VoiceAudio {
    final int rate;
    final short[] samples;
    static final String[] MODES={"原声","柔和","清晰"};
    VoiceAudio(short[] data,int hz){samples=data;rate=hz;}
    static short quantize(double x){return (short)Math.max(-32768,Math.min(32767,Math.round(x)));}
    // Blackman-windowed sinc, normalized independently for each fractional delay.
    // Even integer decimation must low-pass before dropping samples.
    short[] convert(int hz)throws InterruptedException{
        if(hz==rate)return samples;
        int size=(int)((long)samples.length*hz/rate);
        short[] out=new short[size];
        int phases=256,half=(int)Math.ceil(18*Math.max(1,rate/(double)hz));
        double fc=Math.min(1,hz/(double)rate)*.91;
        float[][] bank=new float[phases+1][];
        for(int i=0;i<size;i++){
            if((i&16383)==0&&Thread.currentThread().isInterrupted())throw new InterruptedException();
            long pos=(long)i*rate;
            int base=(int)(pos/hz),p=(int)(((pos%hz)*phases+hz/2)/hz);
            float[] taps=bank[p];
            if(taps==null){
                bank[p]=taps=new float[half*2];
                double sum=0;
                for(int j=0;j<taps.length;j++){
                    double x=Math.PI*(j-half+1-p/(double)phases),a=x/half;
                    double win=.42+.5*Math.cos(a)+.08*Math.cos(2*a);
                    taps[j]=(float)((x==0?fc:Math.sin(fc*x)/x)*win);sum+=taps[j];
                }
                for(int j=0;j<taps.length;j++)taps[j]/=sum;
            }
            double y=0;
            int start=base-half+1;
            for(int j=Math.max(0,-start),end=Math.min(taps.length,samples.length-start);j<end;j++)
                y+=samples[start+j]*taps[j];
            out[i]=quantize(y);
        }
        return out;
    }
    VoiceAudio master(int mode)throws InterruptedException{
        int hz=rate==24000||rate==32000||rate==44100||rate==48000?rate:rate<24000?24000:48000;
        short[] src=convert(hz);
        if(mode==0)return new VoiceAudio(src,hz);
        boolean soft=mode==1;
        int n=src.length;
        float[] wave=new float[n];
        // Two-pole Butterworth rumble filter. Fade the onset of each new
        // synthetic phrase after digital silence to remove step transients.
        double k=Math.tan(Math.PI*(soft?78:88)/hz),norm=1/(1+Math.sqrt(2)*k+k*k);
        double a1=2*(k*k-1)*norm,a2=(1-Math.sqrt(2)*k+k*k)*norm;
        double x1=0,x2=0,y1=0,y2=0;
        int fade=hz/250,quiet=hz,age=0;
        int tail=0;
        for(int i=n-1;i>=0;i--){
            if(src[i]==0)tail++;
            else{
                if(tail>=hz/100||i==n-1)
                    for(int j=0;j<fade&&i-j>=0;j++)wave[i-j]=(float)(.5+.5*Math.cos(Math.PI*j/fade));
                tail=0;
            }
        }
        for(int i=0;i<n;i++){
            if(src[i]==0)quiet++;
            else{if(quiet>=hz/100)age=0;quiet=0;}
            double x=src[i]/32768.0*(1-wave[i]);
            if(age<fade)x*=.5-.5*Math.cos(Math.PI*age/fade);
            age++;
            double y=norm*(x-2*x1+x2)-a1*y1-a2*y2;
            x2=x1;x1=x;y2=y1;y1=y;
            wave[i]=(float)y;
        }
        // Symmetric FIR split: only attenuate the upper band during sibilants.
        int radius=hz/12000;
        double smooth=0,hi=0,all=0,atten=0,power=0,peak=0;
        double detector=1-Math.exp(-1/(.003*hz)),attack=1-Math.exp(-1/(.002*hz)),release=1-Math.exp(-1/(.055*hz));
        int active=0;
        float[] shaped=new float[n];
        double presence=1-Math.exp(-2*Math.PI*850/hz);
        for(int i=0;i<n;i++){
            if((i&16383)==0&&Thread.currentThread().isInterrupted())throw new InterruptedException();
            double x=wave[i],low=x;
            for(int j=1;j<=radius;j++)low+=wave[Math.max(0,i-j)]+wave[Math.min(n-1,i+j)];
            low/=2*radius+1;
            double high=x-low;
            hi+=detector*(high*high-hi);all+=detector*(x*x-all);
            double target=Math.min(1,Math.max(0,(hi/(all+1e-6)-.09)*2.6))*Math.min(1,hi/.00012);
            atten+=(target>atten?attack:release)*(target-atten);
            smooth+=presence*(x-smooth);
            double v=x-high*(soft?.09+.48*atten:.33*atten)+(soft?0:.14*(low-smooth));
            shaped[i]=(float)v;
            if(all>1e-5){power+=v*v;active++;}
            peak=Math.max(peak,Math.abs(v));
        }
        double gain=Math.min(2.5,.095/Math.sqrt(power/Math.max(1,active)+1e-10));
        gain=Math.min(gain,1.1/Math.max(peak,1e-6));
        short[] out=new short[n];
        for(int i=0;i<n;i++){
            double v=shaped[i]*gain;
            if(Math.abs(v)>.71)v=Math.copySign(.71+.16*Math.tanh((Math.abs(v)-.71)/.16),v);
            out[i]=quantize(v*32767);
        }
        return new VoiceAudio(out,hz);
    }
    void save(File file)throws IOException{
        int bytes=samples.length*2;
        ByteBuffer b=ByteBuffer.allocate(44+bytes).order(ByteOrder.LITTLE_ENDIAN);
        b.putInt(0x46464952).putInt(bytes+36).putInt(0x45564157).putInt(0x20746d66).putInt(16);
        b.putShort((short)1).putShort((short)1).putInt(rate).putInt(rate*2).putShort((short)2).putShort((short)16);
        b.putInt(0x61746164).putInt(bytes).asShortBuffer().put(samples);
        try(FileOutputStream stream=new FileOutputStream(file)){stream.write(b.array());}
    }
}
