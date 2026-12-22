package cn.feather.pocket;

final class Styles {
    static final String[] names={"爆款带货","痛点解决","省钱推荐","闺蜜种草","场景营销","专业讲解","直播促单","黄金三秒"};
    static final String[] rules={
        "开头点名目标顾客，突出一个购买理由",
        "先提生活困扰，再推荐商品",
        "讲如何按需选购避免买错，不报价格",
        "像朋友聊天一样推荐，不虚构亲测",
        "从具体生活场景带出商品",
        "用已知细节解释选购要点",
        "用直播间语气邀请观众挑选，不制造紧迫感",
        "首句不超十字，直接切入需求"};
    static final String[] examples={"想给通勤找个帆布包吗？","出门总有小东西没处放？","帆布包怎么选才不浪费？","你也喜欢条纹帆布包吗？",
        "周末逛街想带什么包？","帆布包怎么挑尺寸？","直播间有喜欢条纹的朋友吗？","出门带什么包？"};
    static String details(String name){
        switch(name){
            case "椅套":return "套在原来的椅子上，就能给椅面换个样子";
            case "折叠椅":return "用完可以折起来收纳";
            case "太阳能灯":return "利用太阳能供电";
            default:return "";
        }
    }
    static String local(android.content.Context c,int p,String item,String facts,int length)throws Exception{
        return local(c,p,Offer.split(item,"",facts),length);
    }
    static String local(android.content.Context c,int p,Offer o,int length)throws Exception{
        if(o.item.isEmpty())throw new java.io.IOException("请先确认具体商品名");
        String hook="";
        if(p==0&&o.people.isEmpty()&&c!=null){
            try{hook=new Writer(c).question(c,o.item,o.points,p);}
            catch(InterruptedException e){throw e;}
            catch(Exception|LinkageError|OutOfMemoryError e){Render.check();}
        }
        return compose(p,o,hook,length);
    }
    static String compose(int p,String item,String facts,String question){
        return compose(p,Offer.split(item,"",facts),question,0);
    }
    static String compose(int p,Offer o,String q,int length){
        String item=o.item,who=o.people,points=o.points;
        String spoken=who.replaceFirst("^(.+)爱好者$","喜欢$1的朋友");
        if(who.equals("上班族"))spoken="每天上班通勤的朋友";
        if(who.equals("学生党"))spoken="还在上学的朋友";
        String address=spoken.isEmpty()?"":spoken+"，";
        String feature=points.isEmpty()?"":points+"。";
        String product="这款"+item;
        String pain="款式太多，怎么挑才合适？",scene="挑"+item+"的时候",hook="选之前先看这里！";
        String check="对照详情页选好规格",extra="把常用的那款拿来对照一下，差别会更直观。";
        String tip="有几种规格可选的话，先看看哪种更适合你平时的用法。";
        boolean color=points.matches("(?:薄荷绿|深绿色|青绿色|[黑白灰红橙黄绿青蓝紫粉棕金银]色)");
        if(color)feature=points+"这款很抢眼，喜欢这个配色可以重点看看。";
        if(item.endsWith("鞋")){
            product="这双"+(color?points:"")+item;
            pain="一身基础款，总觉得少了点亮色？";
            hook="今天穿哪双？";
            scene="周末和朋友出门，穿上牛仔裤和白T恤";
            check="按脚长对照尺码表";
            if(color){
                feature="配一条深色牛仔裤，"+points+"就成了整身穿搭的亮点。";
                if(points.equals("红色")){hook="试试这一抹红！";feature="白T恤配牛仔裤，脚下这一抹红就很出彩。";
                    if(p==1)feature="不必从头到脚换一套，给平时穿的黑白灰加一点红就行。";
                    if(p==2)feature="先想想衣柜里能搭出几套。牛仔裤、黑长裙，都能跟这抹红搭在一起。";
                    if(p==3)feature="我会拿它配浅色牛仔裤，再拎个红色小包，上下刚好有个呼应。";
                    if(p==4)feature="白衬衫的袖口卷两下，再搭一条直筒裤，鞋子的红色刚好提亮整身。";
                    if(p==5)feature="这双鞋的亮点就是红色。上衣和裤子用同一色系，鞋子会更突出。";
                    if(p==6)feature="喜欢简单搭配的，看这抹红，搭白裤子清爽，配深色裤子更醒目。";
                    if(p==7)feature="穿一身黑，脚下一点红，整套就有了重点。";}
            }else{
                pain="网上挑鞋，最怕选错码？";
                if(feature.isEmpty())feature="先看看鞋型，再想想衣柜里哪条裤子能和它搭一套。";
            }
            extra="换成黑色运动裤，露出一点袜边，又是另一种搭法。";
            tip="如果还想多一点呼应，袜子或帽子可以选个相近的颜色。";
            if(p==5&&color&&!points.equals("红色"))feature="搭配时可以用纯色上衣来衬托这双鞋的"+points+"。";
            if(p==1)extra="下次出门，试着把常穿的鞋换成这一双，看看搭配有什么变化。";
            if(p==2)extra="一双鞋能配好几套衣服，平时就更有机会穿出门。";
            if(p==5)extra="如果两只脚的长度有差别，记得按较长的那只来核对。";
            if(p==7)extra="再换一条浅色牛仔裤，又是一种感觉。";
            if(p==2||p==5)tip="鞋码不同品牌可能有差别，别只看平时穿的码数。";
            if(who.contains("上班")||who.contains("通勤"))extra="上班配直筒裤，下班换条牛仔裤，一双鞋就能搭出两种感觉。";
            if(who.contains("学生"))extra="上课搭牛仔裤，周末换运动裤，再背上日常用的双肩包。";
            if(p==3)tip="周末出门想穿得简单些，一件纯色上衣就够了。";
            if(p==4)scene="明早出门前，想给日常穿搭换个感觉";
        }else if(item.contains("耳机")||item.toLowerCase(java.util.Locale.ROOT).contains("airpods")){
            hook="耳机怎么选？";pain="看了好几个版本，怕买错型号？";scene="早高峰坐地铁，想听听歌";
            check="核对型号和设备兼容性";extra="平时是听歌多，还是接电话多？按最常用的场景来选。";
            tip="下单前再看一眼包装清单，确认选中的是你需要的版本。";
        }else switch(item){
            case "椅套":
                hook="旧椅子换个色！";pain="椅子坐着挺顺手，就是颜色看腻了？";scene="给书桌换了配色，也想让椅子搭一点";
                check="量好椅面的宽度和深度，对照尺码表";extra="选颜色时，可以看看它和桌面、窗帘搭不搭。";
                tip="家里用的是带扶手的椅子，还要留意椅面和扶手连接的位置。";
                if(points.equals(details(item)))feature="保留坐惯的椅子，换个椅面颜色，书桌旁就有了新感觉。";break;
            case "折叠椅":
                hook="露营坐哪儿？";pain="出去野餐想带把椅子，又怕车里放不下？";scene="到了营地，刚搭好帐篷想坐下来歇歇";
                check="看看展开的座高和收起的长度";extra="周末去公园野餐，也可以找个树荫坐下来喝杯茶。";
                tip="量后备箱的时候，别忘了给帐篷和其他行李留点空间。";
                if(points.equals(details(item)))feature="到地方展开就能坐，收摊时折起来，装车也方便。";break;
            case "太阳能灯":
                hook="院门口太暗？";pain="晚上回家，找钥匙还得开手机照明？";scene="天黑回到家，想照亮门前的小路";
                check="看看灯和太阳能板怎么安装";extra="先在院子里走一圈，找出晚上最想照亮的地方。";
                tip="再看看白天有没有树枝或屋檐挡住阳光。";
                if(points.equals(details(item)))feature="把太阳能板装在向阳处，给门前的小路添一盏灯。";break;
            case "牙刷":
                hook="该换牙刷了吗？";pain="挑牙刷，只看颜色够吗？";scene="早晚刷牙的时候";check="对照刷头大小和刷毛类型";
                extra="家里几个人一起买，可以用不同颜色区分各自的牙刷。";tip="下单前再看看包装里有几支，按人数选就好。";break;
            case "保温杯":case "水杯":
                hook="出门带哪只杯？";scene="每天出门，想把水杯放进包侧袋";pain="杯子买回来才发现放不进杯架？";
                check="对照杯底直径和容量";extra="拿平时用的杯子比一比，容量有多大就好判断了。";
                tip="常开车的话，再量一下车里的杯架宽度。";break;
            case "帆布包":case "背包":
                hook="出门带什么包？";scene="早上赶着出门，想把随身物品装在一起";pain="喜欢包的样子，又怕装不下常用的东西？";
                check="对照包身尺寸";extra="把平时常带的东西摆在一起，看看最大的那件有多宽。";tip="还要带电脑的话，记得连保护套一起量。";break;
        }
        if(feature.isEmpty())feature="先"+check+"，再决定选哪款。";
        String more=length>0?extra+(length>1?tip:""):"";
        String start;
        String end;
        switch(p){
            case 1:start=address+pain+"试试"+product+"。";end="点开链接，看看哪款适合你。";break;
            case 2:start=address+"想把钱花在合适的地方，先"+check+"。再看"+product+"。";end="点开商品页比一比，按需选就好。";break;
            case 3:start=address+"给你安利一下"+product+"。";end="心动的话，点开链接挑一款吧！";break;
            case 4:start=address+scene+"，不妨看看"+product+"。";end="点进商品页，选好再下单。";break;
            case 5:start=address+"挑"+item+"，建议先"+check+"。";end="点开详情页，核对好了再入手。";break;
            case 6:start=(spoken.isEmpty()?"直播间的朋友":spoken)+"，看这里！今天给大家推荐"+product+"！";end="点开下方商品卡，选好款式就能下单。";break;
            case 7:start=hook+address+"看看"+product+"。";end="喜欢就点下方链接。";break;
            default:
                if(!q.contains(item)||q.length()>22||!q.endsWith("？")||q.contains("帆布包")||q.contains("爱好者"))q="";
                start=address+q+"推荐你看看"+product+"。";end="点开下方链接，"+check+"，合适就下单吧！";
        }
        // For an inferred audience, let the scene address the buyer instead of reciting the label.
        boolean inferred=who.equals(Offer.suggested(item))||who.equals("喜欢露营或钓鱼的朋友");
        if(inferred){
            if(p==1)start=pain+"试试"+product+"。";
            if(p==2)start="买"+item+"之前，先"+check+"，省得买错来回换。";
            if(p==3)start="给你安利一下"+product+"。";
            if(p==4)start=scene+"，不妨看看"+product+"。";
            if(p==5)start="挑"+item+"，建议先"+check+"。";
            if(p==7)start=hook+"看看"+product+"。";
            if(points.equals(details(item))){
                switch(item){
                    case "折叠椅":
                        if(p==1)feature="出发前折好放进后备箱，到了草地上再展开，歇脚就有了地方。";
                        if(p==3)feature="周末和朋友去河边，带上它就能坐下来慢慢聊，走的时候折起来就好。";
                        if(p==4)feature="坐着慢慢等日落，回家时折起来就能带走。";
                        if(p==5)feature="座高关系到坐姿，折起来有多长，则决定它能放在哪儿。";
                        if(p==7)feature="展开就能坐，走时折起来，下一站还用得上。";
                        break;
                    case "椅套":
                        if(p==1)feature="把椅面包起来，换个颜色，坐惯的那把椅子还能接着用。";
                        if(p==2)feature="如果只是想换个配色，给椅面换个套就够了。";
                        if(p==3)feature="不用搬走整把椅子，挑个和桌垫呼应的颜色，书桌边就有新鲜感了。";
                        if(p==4)feature="选个和桌垫相近的颜色，椅面和桌面看起来会更协调。";
                        if(p==5)feature="图里是装好后的样子，链接里选的是椅套，记得看适配的椅型。";
                        if(p==7)feature="换掉椅面的颜色，坐惯的椅子照样留着。";
                        break;
                    case "太阳能灯":
                        if(p==1)feature="让太阳能板白天接收阳光，晚上回家时，门前也能有盏灯。";
                        if(p==3)feature="家里有个小院子的话，可以给常走的那段路添一点光。";
                        if(p==4)feature="灯照着常走的路，太阳能板要选白天能晒到太阳的位置。";
                        if(p==5)feature="灯要照到你常走的地方，太阳能板要能晒到太阳，两个位置都要看。";
                        if(p==7)feature="门前添一盏灯，晚上进门找钥匙就方便些。";
                        break;
                }
            }
        }
        if(item.endsWith("鞋")&&who.equals(item+"爱好者")){
            if(p==0)start=(color?"一身基础款，怎么穿出自己的风格？":"在给日常穿搭找一双新鞋吗？")+"看看"+product+"。";
            if(p==1)start=pain+"试试"+product+"。";
            if(p==3)start="给爱搭配的朋友安利一下"+product+"。";
            if(p==4)start="周末约了朋友喝咖啡，想穿得简单又有点变化？试试"+product+"。";
            if(p==2)start="想买一双能常穿的鞋？看看"+product+"。";
            if(p==5)start="看中"+product+"，先"+check+"。";
            if(p==7)start=hook+"看看"+product+"。";
        }
        if(length>0&&p==5&&inferred&&item.equals("太阳能灯"))more="在墙边和树下，日照时间可能不一样。"+(length==2?"打算装在院门口的朋友，可以先看看屋檐会不会遮光。":"");
        if((start.contains(check)||end.contains(check))&&feature.startsWith("先"+check))feature="";
        String draft=start+feature+more+end;
        if(draft.length()>166)draft=start+feature+end;
        if(draft.length()>180)draft=product+"，"+feature+end;
        return draft;
    }
}
