package cn.feather.pocket;

import ai.onnxruntime.*;
import android.content.Context;
import java.io.*;
import java.nio.*;
import java.util.*;
import static java.nio.charset.StandardCharsets.*;

final class Writer {
    private final byte[][] tokens;
    private final Map<String,Integer> ranks=new HashMap<>();
    Writer(Context ctx)throws IOException{
        try(DataInputStream in=new DataInputStream(new BufferedInputStream(ctx.getAssets().open("qwen.vocab")))){
            tokens=new byte[in.readInt()][];
            for(int i=0;i<tokens.length;i++){
                byte[] b=new byte[in.readUnsignedShort()];in.readFully(b);
                tokens[i]=b;ranks.put(new String(b,ISO_8859_1),i);
            }
        }
    }
    void encode(List<Long> ids,String text){
        ArrayList<String> parts=new ArrayList<>();
        for(byte b:text.getBytes(UTF_8))parts.add(String.valueOf((char)(b&255)));
        while(true){
            int best=Integer.MAX_VALUE,pos=-1;
            for(int i=1;i<parts.size();i++){
                Integer id=ranks.get(parts.get(i-1)+parts.get(i));
                if(id!=null && id<best){best=id;pos=i;}
            }
            if(pos<0)break;
            parts.set(pos-1,parts.get(pos-1)+parts.remove(pos));
        }
        for(String part:parts)ids.add(ranks.get(part).longValue());
    }
    void message(List<Long> ids,String role,String content){
        ids.add(151644L);encode(ids,role+"\n");encode(ids,content);
        ids.add(151645L);encode(ids,"\n");
    }
    static synchronized String model(Context ctx)throws Exception{
        File f=new File(ctx.getNoBackupFilesDir(),"qwen-41834041.onnx");
        if(f.length()!=512096557L){
            File tmp=new File(f+".tmp");
            try(InputStream in=ctx.getAssets().open("qwen.onnx");OutputStream out=new FileOutputStream(tmp)){
                int n;byte[] buf=new byte[262144];
                while((n=in.read(buf))!=-1){Render.check();out.write(buf,0,n);}
            }
            if(tmp.length()!=512096557L||!tmp.renameTo(f))throw new IOException("请检查手机可用存储空间");
        }
        return f.getPath();
    }
    static OnnxTensor tensor(OrtEnvironment e,long[] x)throws OrtException{
        return OnnxTensor.createTensor(e,LongBuffer.wrap(x),new long[]{1,x.length});
    }
    String draft(Context ctx,String item,String facts)throws Exception{return draft(ctx,item,facts,0);}
    String draft(Context ctx,String item,String facts,int preset)throws Exception{
        return Styles.compose(preset,item,facts,question(ctx,item,facts,preset));
    }
    String question(Context ctx,String item,String facts,int preset)throws Exception{
        List<Long> prompt=new ArrayList<>();
        message(prompt,"system","你是中文商品主播。"+Styles.rules[preset]+"。只写一句简短自然的问句，不编造参数、功效或使用经历。");
        message(prompt,"user","帆布包，蓝白条纹，双提手。");
        message(prompt,"assistant",Styles.examples[preset]);
        message(prompt,"user",item+"，"+facts);
        prompt.add(151644L);encode(prompt,"assistant\n");
        long[] ids=new long[prompt.size()];
        for(int i=0;i<ids.length;i++)ids[i]=prompt.get(i);
        OrtEnvironment env=OrtEnvironment.getEnvironment();
        ByteArrayOutputStream answer=new ByteArrayOutputStream();
        try(OrtSession.SessionOptions opt=new OrtSession.SessionOptions()){
            opt.setIntraOpNumThreads(4);opt.setInterOpNumThreads(1);
            opt.setCPUArenaAllocator(false);opt.setMemoryPatternOptimization(false);
            opt.addConfigEntry("session.disable_prepacking","1");
            // Mask a single dummy cache slot to avoid zero-sized JNI tensor buffers.
            try(OrtSession session=env.createSession(model(ctx),opt);
                OnnxTensor empty=OnnxTensor.createTensor(env,FloatBuffer.allocate(128),new long[]{1,2,1,64})){
                OrtSession.Result past=null;
                int length=0;
                try{
                    for(int step=0;step<48;step++){
                        Render.check();
                        long[] pos=new long[ids.length];
                        for(int i=0;i<pos.length;i++)pos[i]=length++;
                        long[] mask=new long[length+1];Arrays.fill(mask,1);mask[0]=0;
                        try(OnnxTensor input=tensor(env,ids);OnnxTensor att=tensor(env,mask);OnnxTensor positions=tensor(env,pos)){
                            Map<String,OnnxTensor> map=new HashMap<>();
                            map.put("input_ids",input);map.put("attention_mask",att);map.put("position_ids",positions);
                            for(int n=0;n<48;n++){
                                String key=(n/2)+(n%2==0?".key":".value");
                                map.put("past_key_values."+key,past==null?empty:(OnnxTensor)past.get("present."+key).get());
                            }
                            OrtSession.Result next=session.run(map);
                            if(past!=null)past.close();past=next;
                            FloatBuffer logits=((OnnxTensor)past.get(0)).getFloatBuffer();
                            int offset=logits.limit()-151936,best=0;
                            for(int j=1;j<151646;j++)if(logits.get(offset+j)>logits.get(offset+best))best=j;
                            if(best>=tokens.length)break;
                            answer.write(tokens[best]);ids=new long[]{best};
                            String s=answer.toString("UTF-8");
                            if(s.endsWith("？")||s.endsWith("?"))break;
                        }
                    }
                }finally{if(past!=null)past.close();}
            }
        }
        String s=answer.toString("UTF-8").trim();
        s=s.replace("?", "？").replace("“","").replace("”","");
        int start=Math.max(s.lastIndexOf("。"),s.lastIndexOf("！"));
        if(start>=0)s=s.substring(start+1).trim();
        String source=item+facts;
        for(char color:"红橙黄绿青蓝紫粉棕黑白灰金银".toCharArray())
            if(s.indexOf(color)>=0 && source.indexOf(color)<0)s="";
        if(!s.endsWith("？")||s.length()<5||s.length()>48||
                s.matches("(?s).*(功效|清洁|有效|美白|舒适|防滑|柔软|健康|耐用|材质|安全|[0-9折赠抢元�]).*"))
            s="";
        return s;
    }
}
