package cn.feather.pocket;
import com.k2fsa.sherpa.onnx.*;
import android.content.Context;
import java.io.*;
import java.util.*;

final class Speech {
    private static void copy(InputStream in,File f)throws IOException{
        try(OutputStream out=new BufferedOutputStream(new FileOutputStream(f))){
            byte[] b=new byte[65536]; int n;
            while((n=in.read(b))!=-1)out.write(b,0,n);
        }
    }
    private static String prepare(Context ctx)throws Exception{
        File dir=new File(ctx.getNoBackupFilesDir(),"kokoro-04-bilingual");
        String path=dir.getCanonicalPath()+"/";
        File marker=new File(dir,"ready");
        if(marker.isFile())return path;
        if(!dir.isDirectory()&&!dir.mkdirs())throw new IOException("无法准备语音资源");
        for(String name:ctx.getAssets().list("tts")){
            Render.check();
            try(InputStream in=ctx.getAssets().open("tts/"+name)){
                copy(in,new File(dir,name));
            }
        }
        marker.createNewFile();return path;
    }
    static double synth(Context ctx,String text,int sid,float speed,File wav)throws Exception{
        return synth(ctx,text,sid,0,speed,wav);
    }
    static synchronized double synth(Context ctx,String text,int sid,int english,float speed,File wav)throws Exception{
        String p=prepare(ctx);
        Set<String> dict=Bilingual.LATIN.matcher(text).find()?Bilingual.lexicon(p+"lexicon-us-en.txt"):Collections.emptySet();
        List<Bilingual.Line> plan=Bilingual.plan(text,sid,english,dict);
        OfflineTtsKokoroModelConfig k=new OfflineTtsKokoroModelConfig();
        k.setModel(p+"model.int8.onnx");k.setVoices(p+"voices.bin");k.setTokens(p+"tokens.txt");
        k.setLexicon(p+"lexicon-zh.txt,"+p+"lexicon-us-en.txt");
        OfflineTtsConfig cfg=new OfflineTtsConfig();
        cfg.getModel().setKokoro(k);cfg.getModel().setNumThreads(3);
        cfg.setRuleFsts(p+"date-zh.fst,"+p+"number-zh.fst,"+p+"phone-zh.fst");
        cfg.setMaxNumSentences(1);
        Render.check();
        OfflineTts tts=new OfflineTts(null,cfg);
        try{
            Render.check();
            if(tts.numSpeakers()<=sid)throw new IOException("未能加载音色");
            int hz=tts.sampleRate(),len=0;
            float[] joined=new float[hz*30];
            for(Bilingual.Line line:plan){
                Render.check();
                GeneratedAudio part=tts.generateWithCallback(line.text,line.sid,speed,buf->Thread.currentThread().isInterrupted()?0:1);
                Render.check();
                if(part==null||part.getSampleRate()!=hz||part.getSamples().length==0)throw new IOException("请检查对应段落的口播文字");
                float[] samples=part.getSamples();
                if(len>0)len+=hz/20;
                if(samples.length>joined.length-len)throw new IOException("配音超过 30 秒，请缩短文案或加快语速");
                int ramp=Math.min(hz/250,samples.length/2);
                for(int i=0;i<samples.length;i++){
                    float gain=plan.size()==1?1:Math.min(1f,Math.min(i,samples.length-1-i)/(float)Math.max(1,ramp));
                    joined[len++]=samples[i]*gain;
                }
            }
            GeneratedAudio a=new GeneratedAudio(Arrays.copyOf(joined,len),hz);
            double seconds=(double)a.getSamples().length/a.getSampleRate();
            if(seconds>30)throw new IOException("配音超过 30 秒，请缩短文案或加快语速");
            if(seconds<1)throw new IOException("配音不足 1 秒，请多写几个字");
            if(!a.save(wav.getAbsolutePath()))throw new IOException("保存配音失败");
            android.util.Log.i("Pocket","Kokoro sid="+sid+" seconds="+seconds);
            return seconds;
        }finally{tts.release();}
    }
}

