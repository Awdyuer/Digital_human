package cn.feather.pocket;

import java.util.*;
import java.util.regex.*;
import java.io.*;

// Keep a single voice within each sentence. Chinese clauses can include English brands.
final class Bilingual {
    static final Pattern LATIN=Pattern.compile("[a-zA-Z]");
    static final Pattern HAN=Pattern.compile("[一-龥]");
    static final Pattern END=Pattern.compile("[。！？!?\\n]+|(?<![0-9])\\.(?![a-zA-Z])|\\.(?![0-9a-zA-Z])");
    static final Pattern WORD=Pattern.compile("[A-Za-z]+(?:'[A-Za-z]+)*|\\$?[0-9]+(?:\\.[0-9]+)?%?");
    static final String[] small="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(" ");
    static final String[] tens="- - twenty thirty forty fifty sixty seventy eighty ninety".split(" ");
    static final Set<String> spell=new HashSet<>(Arrays.asList("USB","LED","LCD","HD","UHD","AI","IP","UV","PC","USA","UK","GPS","ANC","RGB","DIY","TV","NFC","SSD","RAM","CPU","GPU","MP","VR","AR","QR","HDMI"));
    static final class Line {
        final String text;final int sid;
        Line(String text,int sid){this.text=text;this.sid=sid;}
    }
    static String count(int n){
        if(n<20)return small[n];
        if(n<100)return tens[n/10]+(n%10==0?"":" "+small[n%10]);
        int d=n<1000?100:1000;
        return count(n/d)+(d==100?" hundred":" thousand")+(n%d==0?"":" "+count(n%d));
    }
    static String number(String token){
        boolean money=token.startsWith("$"),percent=token.endsWith("%");
        String[] parts=token.replace("$","").replace("%","").split("\\.");
        String s=parts[0];
        StringBuilder b=new StringBuilder();
        if(s.length()>6||s.startsWith("0")&&s.length()>1){
            for(char c:s.toCharArray())b.append(small[c-'0']).append(' ');
        }else b.append(count(Integer.parseInt(s)));
        if(parts.length>1){
            b.append(" point");
            for(char c:parts[1].toCharArray())b.append(' ').append(small[c-'0']);
        }
        if(money)b.append(s.equals("1")&&parts.length==1?" dollar":" dollars");
        if(percent)b.append(" percent");
        return b.toString();
    }
    static Set<String> lexicon(String path)throws IOException{
        Set<String> set=new HashSet<>(200000);
        try(BufferedReader in=new BufferedReader(new InputStreamReader(new FileInputStream(path),"UTF-8"))){
            for(String line;(line=in.readLine())!=null;){
                int i=line.indexOf(' ');if(i>0)set.add(line.substring(0,i));
            }
        }
        return set;
    }
    static String pronounce(String raw,boolean english,Set<String> dict){
        String s=raw.replace('’','\'').replaceAll("(?i)wi-fi","wifi").replaceAll("(?i)\\btype-c\\b","type C");
        if(english)s=s.replaceAll("(?<=\\d),(?=\\d{3}\\b)","").replace("&"," and ");
        StringBuffer buf=new StringBuffer();
        Matcher m=WORD.matcher(s);
        while(m.find()){
            String token=m.group(),v=token.toLowerCase(Locale.US);
            if(!LATIN.matcher(token).find()){
                if(!english&&!token.startsWith("$"))continue;
                v=number(token);
            }else if(spell.contains(token)||!dict.contains(v)){
                // The engine silently drops unknown words. Prefer spelling a model code.
                StringBuilder b=new StringBuilder();
                for(char c:v.toCharArray())if(c>='a'&&c<='z')b.append(c).append(' ');
                v=b.toString().trim();
            }
            m.appendReplacement(buf,Matcher.quoteReplacement(" "+v+" "));
        }
        m.appendTail(buf);
        return buf.toString().replaceAll("[ \\t]+"," ").replaceAll(" +([,.!?，。！？])","$1").trim();
    }
    static List<Line> plan(String text,int zh,int en,Set<String> dict){
        List<Line> lines=new ArrayList<>();
        if(!LATIN.matcher(text).find()){lines.add(new Line(text,zh));return lines;}
        Matcher m=END.matcher(text);int start=0;
        while(start<text.length()){
            int end=m.find()?m.end():text.length();
            String s=text.substring(start,end).trim();start=end;
            if(!s.matches("(?s).*[一-龥a-zA-Z0-9].*"))continue;
            boolean english=!HAN.matcher(s).find();
            lines.add(new Line(pronounce(s,english,dict),english?en:zh));
        }
        return lines;
    }
    static double weight(String s){
        double n=0;
        for(char c:s.toCharArray())n+=c<128?(c==' '?.12:.33):1;
        return n;
    }
    static void captions(List<String> list,String text){
        for(String phrase:text.split("[，。？！、；：,?!;:\\n]+|\\.(?![0-9])")){
            phrase=phrase.trim();
            if(!HAN.matcher(phrase).find()&&phrase.length()>29){
                // Balance short English phrases so the last word is not flashed alone.
                while(phrase.length()>29){
                    int aim=Math.round(phrase.length()/(float)((phrase.length()+28)/29));
                    int best=0;
                    for(int i=1;i<=29;i++)if(phrase.charAt(i)==' '&&(best==0||Math.abs(aim-i)<Math.abs(aim-best)))best=i;
                    if(best==0)break;
                    list.add(phrase.substring(0,best));phrase=phrase.substring(best).trim();
                }
            }
            StringBuilder b=new StringBuilder();
            Matcher m=Pattern.compile("[A-Za-z0-9]+(?:[.'’%-][A-Za-z0-9]+)*%?|[^\\s]").matcher(phrase);
            int end=0;
            while(m.find()){
                String token=m.group();boolean space=m.start()>end;
                if(b.length()>0&&(weight(b.toString())+weight(token)>12||b.length()+token.length()>29)){
                    list.add(b.toString());b.setLength(0);
                }
                if(space&&b.length()>0)b.append(' ');
                b.append(token);end=m.end();
            }
            if(b.length()>0)list.add(b.toString());
        }
    }
}
