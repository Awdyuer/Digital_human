package cn.feather.pocket;

import android.graphics.*;
import java.util.*;

final class Captions {
    final List<String> lines=new ArrayList<>();
    final Paint ink=new Paint(Paint.ANTI_ALIAS_FLAG);
    int[] starts;
    Captions(String text){
        if(Bilingual.LATIN.matcher(text).find())Bilingual.captions(lines,text);
        else for(String part:text.split("[，。？！、；：,.?!;：\\s]+")){
            int n=part.codePointCount(0,part.length());
            while(n>0){
                int count=n<=13?n:n<=24?(n+1)/2:12;
                int end=part.offsetByCodePoints(0,count);
                lines.add(part.substring(0,end));part=part.substring(end);n-=count;
            }
        }
        ink.setTypeface(Typeface.DEFAULT_BOLD);
    }
    void align(short[] pcm,int total){
        if(lines.isEmpty())return;
        double[] loud=new double[total];double peak=0;
        for(int i=0;i<pcm.length;i++)loud[i/640]+=Math.abs((int)pcm[i]);
        for(double v:loud)peak=Math.max(peak,v);
        double[] voiced=new double[total+1];
        for(int i=0;i<total;i++)voiced[i+1]=voiced[i]+(loud[i]>.045*peak?1:.25);
        starts=new int[lines.size()+1];starts[lines.size()]=total;
        double weight=0,done=0;
        for(String s:lines)weight+=Bilingual.weight(s)+.8;
        for(int i=1;i<lines.size();i++){
            done+=Bilingual.weight(lines.get(i-1))+.8;
            double target=voiced[total]*done/weight,best=Double.MAX_VALUE;
            int lo=Math.min(total-1,starts[i-1]+4);
            starts[i]=lo;
            for(int k=lo;k<total;k++){
                double d=Math.abs(voiced[k]-target);
                double cost=d+Math.min(9,35*loud[k]/(peak+1));
                if(cost<best){best=cost;starts[i]=k;}
                if(d>14 && voiced[k]>target)break;
            }
        }
    }
    void draw(Canvas canvas,float frame){
        if(starts==null)return;
        int j=0;
        while(j+1<lines.size() && starts[j+1]<=frame)j++;
        String s=lines.get(j);
        float f=(frame-starts[j]+1f)/Math.max(1,starts[j+1]-starts[j]);
        ink.setTextSize(26);ink.setTextSize(Math.min(26,26*368/Math.max(1,ink.measureText(s))));
        float width=ink.measureText(s),x=216-width/2,base=632;
        ink.setColor(0xea102e2b);canvas.drawRoundRect(x-15,base-32,x+width+15,base+12,13,13,ink);
        ink.setColor(Color.WHITE);canvas.drawText(s,x,base,ink);
        canvas.save();canvas.clipRect(x-2,base-33,x+width*Math.min(1,f*1.08f),base+10);
        ink.setColor(0xffbdf89a);canvas.drawText(s,x,base,ink);canvas.restore();
    }
}
