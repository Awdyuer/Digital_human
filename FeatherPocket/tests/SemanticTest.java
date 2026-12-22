package cn.feather.pocket;
import java.util.*;
public class SemanticTest {
    static void check(String n,String p,String f,String expected,String audience,String feature){
        Offer o=Offer.split(n,p,f);
        if(!expected.equals(o.item)||!audience.equals(o.people)||!feature.equals(o.points))
            throw new AssertionError(n+" => "+o.item+"/"+o.people+"/"+o.points);
    }
    public static void main(String[] args){
        check("运动鞋爱好者","","画面里最显眼的是红色","运动鞋","运动鞋爱好者","红色");
        check("运动鞋爱好者","上班族","红色","运动鞋","上班族","红色");
        check("跑步爱好者","","","","跑步爱好者","");
        check("露营爱好者专用折叠椅","","可折叠","折叠椅","露营爱好者","可折叠");
        check("保温杯","","适合上班族，带提手","保温杯","上班族","带提手");
        check("红色运动鞋","","红色","运动鞋","喜欢运动穿搭的朋友","红色");
        check("AirPods Pro 3","","","AirPods Pro 3","通勤路上爱听歌的朋友","");
        check("上班族，帆布包，双提手","","","帆布包","上班族","双提手");
        check("学生党","","","","学生党","");
        check("适合学生党的红色运动鞋","","","运动鞋","学生党","红色");
        check("跑步爱好者专属","","","","跑步爱好者","");
        check("上班族专用的保温杯","","","保温杯","上班族","");
        int count=0;
        for(String item:new String[]{"运动鞋爱好者","折叠椅","椅套","太阳能灯","帆布包","耳机","保温杯","键盘","牙刷"}){
            Offer o=Offer.split(item,"",item.equals("运动鞋爱好者")?"画面里最显眼的是红色":Styles.details(item));
            Set<String> drafts=new HashSet<>();
            for(int i=0;i<8;i++)for(int len=0;len<3;len++){
                String text=Styles.compose(i,o,"",len);
                if(!text.contains(o.item)||text.matches(".*(这款运动鞋爱好者|这双运动鞋爱好者|画面里|最显眼|全网最低|防滑|减震|透气|防水|亲测|仅剩|限时|IP6).*")||
                    !drafts.add(text)||text.length()>180||!text.contains("点"))throw new AssertionError(text);
                if(item.equals("运动鞋爱好者")&&len==2)System.out.println(text);
                count++;
            }
        }
        System.out.println("PASS "+count);
    }
}
