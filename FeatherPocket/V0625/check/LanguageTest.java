package cn.feather.pocket;
import java.util.*;
public class LanguageTest {
 public static void main(String[] args)throws Exception{
  Set<String> dict=Bilingual.lexicon("assets/tts/lexicon-us-en.txt");
  String en="Looking for a pair of wireless earbuds? Take a closer look at these white earbuds and their charging case. Check the details before you order.";
  String both="大家好，今天来看看这款 AirPods Pro。\nTake a closer look at these white earbuds. The charging case fits in your pocket.\n喜欢这种入耳式设计，记得先确认手机是否兼容。";
  for(String text:new String[]{en,both,"Save 20 percent on 2 items. USB and LED. AirPods Pro 3.","Welcome! 你好，欢迎光临。Only $19.99 today. Get 20% off."}){
   for(Bilingual.Line line:Bilingual.plan(text,11,1,dict))System.out.println(line.sid+" "+line.text);
   List<String> lines=new ArrayList<>(); Bilingual.captions(lines,text);System.out.println(lines);
  }
  List<Bilingual.Line> plan=Bilingual.plan(both,11,1,dict);
  if(plan.size()!=4||plan.get(0).sid!=11||plan.get(1).sid!=1||plan.get(3).sid!=11)throw new AssertionError();
  if(!Bilingual.number("20%").equals("twenty percent")||!Bilingual.number("$12.5").equals("twelve point five dollars"))throw new AssertionError();
 }
}
