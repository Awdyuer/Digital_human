import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

// Compare the actual output files on contrasting backgrounds at equal scale.
class Compare68 {
 public static void main(String[] args)throws Exception{
  BufferedImage board=new BufferedImage(1024,960,BufferedImage.TYPE_INT_RGB);
  Graphics2D g=board.createGraphics();
  g.setRenderingHint(RenderingHints.KEY_INTERPOLATION,RenderingHints.VALUE_INTERPOLATION_BILINEAR);
  g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
  int[][] crops={{34,265,364,477},{225,168,584,407},{40,590,558,826}};
  for(int v=0;v<2;v++){
   int l=v*512;
   g.setColor(new Color(0x122332));g.fillRect(l,0,512,60);
   g.setColor(Color.WHITE);g.setFont(new Font("SansSerif",Font.BOLD,25));g.drawString("V0.6."+(7+v),l+215,39);
   for(int row=0;row<3;row++){
    int[] c=crops[row];int top=60+row*300;
    var pic=ImageIO.read(new File("V06"+(7+v)+"/product"+(row==0?0:2)+".png"));
    g.setColor(new Color(row==0?0x90b9c6:0x364e65));g.fillRect(l,top,512,300);
    double scale=Math.min(490.0/(c[2]-c[0]),280.0/(c[3]-c[1]));
    int w=(int)((c[2]-c[0])*scale),h=(int)((c[3]-c[1])*scale);
    int x=l+256-w/2,y=top+150-h/2;
    g.drawImage(pic,x,y,x+w,y+h,c[0],c[1],c[2],c[3],null);
   }
  }
  g.setColor(Color.WHITE);g.fillRect(511,0,2,960);g.dispose();
  ImageIO.write(board,"png",new File("V068/compare.png"));
 }
}
