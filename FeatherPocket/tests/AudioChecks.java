package cn.feather.pocket;

class AudioChecks {
    static short[] tone(int rate,int hz){
        short[] x=new short[rate];
        for(int i=0;i<rate;i++)x[i]=(short)(30000*Math.sin(2*Math.PI*i*hz/rate));
        return x;
    }
    static double rms(short[] x){
        double e=0;
        for(int i=512;i<x.length-512;i++)e+=(double)x[i]*x[i];
        return Math.sqrt(e/(x.length-1024));
    }
    public static void main(String[] args)throws Exception{
        for(int rate:new int[]{8000,16000,22050,24000,32000,44100,48000,96000}){
            VoiceAudio input=new VoiceAudio(tone(rate,1000),rate);
            short[] lip=input.convert(16000);
            if(lip.length!=16000||Math.abs(rms(lip)-21213)>50)throw new AssertionError("passband");
            if(rate>=22050){
                short[] stop=new VoiceAudio(tone(rate,10000),rate).convert(16000);
                if(rms(stop)>12)throw new AssertionError("alias "+rms(stop));
            }
            for(int i=0;i<3;i++){
                VoiceAudio v=input.master(i);
                if(v.samples.length!=v.rate)throw new AssertionError("duration");
                if(i>0)for(short a:v.samples)if(Math.abs((int)a)>28510)throw new AssertionError("peak");
            }
        }
        short[] step=new short[24000];
        java.util.Arrays.fill(step,4000,8000,(short)30000);
        for(int m=1;m<=2;m++){
            short[] filtered=new VoiceAudio(step,24000).master(m).samples;
            if(Math.abs(filtered[4000])>2||Math.abs(filtered[4001])>100)throw new AssertionError("click");
        }
        System.out.println("PASS: 8 rates, 3 modes, duration, peak, attack and alias rejection");
    }
}

