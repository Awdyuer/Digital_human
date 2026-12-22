package cn.feather.pocket;

import java.util.*;
import java.util.regex.*;

// Separate what is sold from who might want it. A person alone is never a product.
final class Offer {
    final String item,people,points;
    private Offer(String n,String p,String d){item=n;people=p;points=d;}
    static final String PERSON="(?:爱好者|发烧友|达人|用户|玩家|人群|一族|上班族|学生党|学生|宝妈|新手|跑者|通勤族|消费者|顾客|朋友|家庭|小白|上班人群)";
    static final Pattern WHO=Pattern.compile("^(?:适用于|推荐给|面向|适合|给|专为)?(.{0,18}?"+PERSON+")(?:设计|打造|使用|专用|必备|首选|推荐|适用)?$");
    static final Pattern PREFIX=Pattern.compile("^(?:适合|专为|给)?(.{0,12}?"+PERSON+")(?:专用的|专用|必备的|的|必备|推荐|首选|适用|款|设计的|打造的)?(.+)$");
    static final Pattern COLOR=Pattern.compile("^(薄荷绿|青绿色|深绿色|浅蓝色|深蓝色|[黑白灰红橙黄绿青蓝紫粉棕金银]色)(.+)$");
    static final Pattern KNOWN=Pattern.compile(".*(?:鞋|椅|灯|椅套|坐垫|帐篷|背包|提包|布包|水杯|保温杯|牙刷|耳机|手表|键盘|鼠标|风扇|手机壳|手机|相机|音箱|外套|连衣裙|球拍|眼镜|雨伞|收纳盒|充电器|充电宝)$");
    static String category(String t){
        if(t.matches(".*(鞋垫|insoles?).*"))return "鞋垫";
        if(t.matches(".*(鞋带|shoelaces?).*"))return "鞋带";
        if(t.matches(".*(耳机套|耳机保护壳|airpods[a-z0-9]*case).*"))return "耳机保护套";
        if(t.matches(".*(跑步鞋|跑鞋|runningshoes?).*"))return "跑鞋";
        if(t.matches(".*(运动鞋|休闲运动鞋|球鞋|sneakers?|sportsshoes?|athleticshoes?).*"))return "运动鞋";
        if(t.matches(".*(帆布包|canvasbag).*"))return "帆布包";
        if(t.matches(".*(保温杯|thermosbottle).*"))return "保温杯";
        if(t.matches(".*(充电宝|powerbank).*"))return "充电宝";
        return "";
    }
    static String suggested(String n){
        if(n.endsWith("鞋"))return "喜欢运动穿搭的朋友";
        if(n.contains("耳机")||n.toLowerCase(Locale.ROOT).contains("airpods"))return "通勤路上爱听歌的朋友";
        switch(n){
            case "折叠椅":return "周末爱露营的朋友";
            case "椅套":return "想给办公椅换个颜色的朋友";
            case "太阳能灯":return "想给院门口添盏灯的朋友";
            case "牙刷":return "准备换牙刷的朋友";
            case "帆布包":case "背包":case "保温杯":case "充电宝":return "每天通勤的朋友";
            default:return "";
        }
    }
    static String clean(String text){
        return text.trim().replaceFirst("^(?:商品名称|商品名|品名|目标人群|人群|卖点|特点)[:：] *","")
            .replaceFirst("^(?:画面里最显眼的是|从图上看，|第一眼看到的是大面积的)","")
            .replaceAll("[，。！？；,.!？]+$","").trim();
    }
    static Offer split(String name,String audience,String facts){
        String n="",p="",explicit=clean(audience);
        Set<String> features=new LinkedHashSet<>();
        for(String field:name.split("[，,。；;丨|\\n]")){
            String part=clean(field);
            if(part.isEmpty())continue;
            Matcher m=WHO.matcher(part);
            if(m.matches()){
                p=m.group(1);
                continue;
            }
            Matcher prefix=PREFIX.matcher(part);
            if(prefix.matches()&&KNOWN.matcher(prefix.group(2)).matches()){
                p=prefix.group(1);part=prefix.group(2);
            }
            if(part.matches("(?:轻便|可折叠|可收纳|[黑白灰红橙黄绿青蓝紫粉棕金银]色|带提手)")){
                features.add(part);continue;
            }
            if(part.matches(".*(?:爱好者|上班族|学生党|宝妈|通勤族|跑者|新手)的?专属")&&p.isEmpty()){
                p=part.replaceFirst("的?专属$","");continue;
            }
            if(n.isEmpty())n=part;
            else features.add(part);
        }
        if(n.isEmpty()&&!p.isEmpty()){
            String root=p.replaceFirst("(爱好者|发烧友|玩家|用户|达人)$","");
            if(KNOWN.matcher(root).matches())n=root;
        }
        if(n.matches("(?i)(?:sneakers?|sports shoes?|running shoes?|chair cover|folding chair|solar light|canvas bag)")){
            String type=Shop.category(n);
            if(!type.isEmpty())n=type;
        }
        Matcher color=COLOR.matcher(n);
        if(color.matches()&&KNOWN.matcher(color.group(2)).matches()){
            n=color.group(2);features.add(color.group(1));
        }
        for(String raw:facts.split("[，,；;。\\n]")){
            String part=clean(raw);
            Matcher who=WHO.matcher(part);
            if(who.matches()){if(p.isEmpty())p=who.group(1);continue;}
            if(!part.isEmpty()&&!part.equals(n)&&!part.equals(explicit))features.add(part);
        }
        if(!explicit.isEmpty())p=explicit.replaceFirst("^(?:适合|面向|推荐给)","");
        if(n.equals(p))p="";
        if(p.isEmpty())p=suggested(n);
        return new Offer(n,p,String.join("，",features));
    }
    static Offer fromImage(String name,String facts,String title){
        Offer base=split(name,"",facts);
        String who=base.people;
        String s=title.toLowerCase(Locale.ROOT);
        if(!base.item.isEmpty()&&title.contains(base.item+"爱好者"))who=base.item+"爱好者";
        else if(s.matches(".*(通勤族|上班族|commuters?).*"))who="每天通勤的朋友";
        else if(s.matches(".*(学生党|学生专用|for students).*"))who="学生党";
        else if(s.matches(".*(跑步爱好者|for runners).*"))who="跑步爱好者";
        else if(s.contains("camping")&&s.contains("fishing"))who="喜欢露营或钓鱼的朋友";
        String extra=base.points;
        if(base.item.endsWith("鞋")&&extra.isEmpty()){
            Matcher color=Pattern.compile("([红黑白灰蓝绿粉]色)|\\b(red|black|white|grey|blue|green|pink)\\b").matcher(s);
            Set<String> colors=new LinkedHashSet<>();
            List<String> en=Arrays.asList("red","black","white","grey","blue","green","pink");
            while(color.find())colors.add(color.group(1)!=null?color.group(1):"红黑白灰蓝绿粉".charAt(en.indexOf(color.group(2)))+"色");
            if(colors.size()==1)extra=colors.iterator().next();
            if(s.matches(".*(系带款|lace[- ]up).*")&&!s.matches(".*(免系带|无系带|no lace).*"))
                extra+=(extra.isEmpty()?"":"，")+"系带设计";
        }
        return new Offer(base.item,who,extra);
    }
}
