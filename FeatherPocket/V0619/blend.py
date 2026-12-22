from pathlib import Path
def src(f):return Path('../V0618/src/'+f+'.java').read_text(encoding='utf8')
def save(f):Path('src/'+f+'.java').write_text(s,encoding='utf8')
s=src('LipGuide').replace('    double referenceTurn;', '''    double referenceTurn,refRoll,cs=1,sn;
    final float[] geometry=new float[1000];
    void pose(int frame){
        double delta=geometry[4*frame]-refRoll;
        cs=Math.cos(delta);sn=Math.sin(delta);
    }''').replace('        ready=false;', '''        ready=false;
        if(action>=0)try(DataInputStream meta=new DataInputStream(new BufferedInputStream(assets.open("face"+action+".dat")))){
            refRoll=meta.readFloat();
            for(int i=0;i<geometry.length;i++)geometry[i]=meta.readFloat();
        }''')
s=s[:s.index('        double skew=')]+'''        double rx=x*cs+y*sn,ry=y*cs-x*sn;
        double skew=Math.max(-.32,Math.min(.32,(turn-referenceTurn)*.29));
        double u=Math.max(0,Math.min(side-1.001,side*.5-.5+(rx+.5)*side/width*(1+skew*Math.signum(rx))));
        double v=Math.max(0,Math.min(side-1.001,side*.5-.5+(ry+.5)*side/width));
        int k=(int)v*side+(int)u;u-=(int)u;v-=(int)v;
        int color=0xff000000;
        for(int b=0;b<=16;b+=8){
            double top=(1-u)*((lips[k]>>b)&255)+u*((lips[k+1]>>b)&255);
            double bottom=(1-u)*((lips[k+side]>>b)&255)+u*((lips[k+side+1]>>b)&255);
            color|=(int)Math.round(top*(1-v)+bottom*v)<<b;
        }
        return color;
    }
}
'''
save('LipGuide')
s=src('Host').replace('    double turn;', '''    double turn;
    final double[] tint=new double[6];
    // Estimate skin differences on either cheek, outside the moving lips.
    void matchSkin(FloatBuffer pred,int mx,int my,int w,double rest,boolean fresh){
        for(int side=0;side<2;side++){
            double[] diff=new double[3];int n=0;
            for(int i=26;i<=32;i+=2)for(int j=-5;j<=10;j+=3){
                int x=Math.round(i*w*.01f)*(side==0?-1:1),y=Math.round(j*w*.01f);
                int px=mx+x,py=my+y;if(px<0||px>=W||py<0||py>=H)continue;
                int rgb=pixels[py*W+px],neutral=rest>0?guide.color(x,y,w,turn):0;
                int k=(int)Math.round(49+152.0*y/w)*S+(int)Math.round(72+152.0*x/w);
                for(int c=0;c<3;c++){
                    double val=pred.get(c*N+k)*255*(1-rest)+rest*((neutral>>(8*c))&255);
                    diff[c]+=Math.max(-20,Math.min(20,((rgb>>(8*c))&255)-val));
                }
                n++;
            }
            for(int c=0;c<3;c++){
                int t=side*3+c;
                double value=diff[c]/Math.max(1,n);
                tint[t]=fresh?value:.55*tint[t]+.45*value;
            }
        }
    }''')
s=s.replace('        if(action!=lastAction || (action>=0 && local>=Product.safeFrames(action))){','''        boolean fresh=action!=lastAction || (action>=0 && local>=Product.safeFrames(action));
        if(fresh){''').replace('turn=local==1?yaw:', 'turn=fresh?yaw:')
start=s.index('                double offset=')
end=s.index('                    if(a<=0)',start)
s=s[:start]+'''                int g=action<0?0:4*(local-1);
                if(action>=0)guide.pose(local-1);
                double angle=action<0?0:guide.geometry[g],cos=Math.cos(angle),sin=Math.sin(angle);
                double left=action<0?.35:Math.max(.198,Math.min(.374,guide.geometry[g+1]+.141));
                double right=action<0?.35:Math.max(.198,Math.min(.374,guide.geometry[g+2]+.141));
                double nose=action<0?.145:Math.max(.119,Math.min(.166,guide.geometry[g+3]-.009));
                matchSkin(pred,mx,my,w,rest,fresh);
                for(int j=0;j<w;j++)for(int i=0;i<w;i++){
                    double rx=(x+i-mx)/(double)w,ry=(y+j-my)/(double)w;
                    double xx=rx*cos+ry*sin,yy=ry*cos-rx*sin;
                    double dx=xx/(xx<0?left:right),dy=yy/.211;
                    double upper=Math.min(1,Math.max(0,(yy+nose)/.058));
                    double a=Math.min(1,Math.max(0,(1-dx*dx-dy*dy)*1.87));
                    a=a*a*(3-2*a)*upper*upper*(3-2*upper);
                    double mix=Math.max(0,Math.min(1,.5+xx*1.7));
'''+s[end:]
s=s.replace('double depth=Math.min(1,Math.max(0,(1-dx*dx-dy*dy)*2.8))*rest*upper;','double depth=rest;').replace('int b=(int)(a*mouth','mouth+=(tint[c]*(1-mix)+tint[c+3]*mix)*(.65+.35*(1-a));\n                        int b=(int)(a*mouth')
save('Host')
