package cn.feather.pocket;
import com.k2fsa.sherpa.onnx.*;
import android.content.Context;
import java.io.*;
import java.util.zip.*;

final class Speech {
    private static void copy(InputStream in,File f)throws IOException{
        try(OutputStream out=new BufferedOutputStream(new FileOutputStream(f))){
            byte[] b=new byte[65536]; int n;
            while((n=in.read(b))!=-1)out.write(b,0,n);
        }
    }
    private static String prepare(Context ctx)throws Exception{
        File dir=new File(ctx.getNoBackupFilesDir(),"kokoro-02b");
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
    static synchronized double synth(Context ctx,String text,int sid,float speed,File wav)throws Exception{
        String p=prepare(ctx);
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
            GeneratedAudio a=tts.generateWithCallback(text,sid,speed,buf->Thread.currentThread().isInterrupted()?0:1);
            Render.check();
            if(a==null||a.getSampleRate()<=0||a.getSamples().length==0)throw new IOException("请检查口播文字");
            double seconds=(double)a.getSamples().length/a.getSampleRate();
            if(seconds>30)throw new IOException("配音超过 30 秒，请缩短文案或加快语速");
            if(seconds<1)throw new IOException("配音不足 1 秒，请多写几个字");
            if(!a.save(wav.getAbsolutePath()))throw new IOException("保存配音失败");
            android.util.Log.i("Pocket","Kokoro sid="+sid+" seconds="+seconds);
            return seconds;
        }finally{tts.release();}
    }
}

