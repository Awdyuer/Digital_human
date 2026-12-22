from pathlib import Path
p=Path('src/Product.java')
s=p.read_text(encoding='utf8')
i=s.index('                    float t=Math.min(1,Math.max(0,(phase-14)')
j=s.index('                }else if(a==9',i)
s=s[:i]+'''                    int[][] path=a==7?LEFT:RIGHT;
                    int k=1;
                    while(k<path.length-1&&phase>path[k][0])k++;
                    int[] p=path[k-1],q=path[k];
                    float t=(phase-p[0])/(float)(q[0]-p[0]);
                    float x=p[1]+(q[1]-p[1])*t,y=p[2]+(q[2]-p[2])*t;
                    place(x+contact*106,y+2,106,1);
'''+s[j:]
s=s.replace('    int[] draw(int[] pixels','''    // Palm knuckle centroids sampled from the 25 fps action timeline. Hold the
    // display position while the hand enters or exits the presentation area.
    static final int[][] LEFT={{0,89,218},{42,95,214},{50,91,248},{58,87,264},{83,90,259},{108,87,267},{133,89,261},{158,96,260},{167,105,241},{175,93,268},{192,93,262},{250,93,262}};
    static final int[][] RIGHT={{0,320,279},{17,320,279},{25,318,286},{58,319,283},{67,322,289},{75,319,229},{83,326,298},{92,316,355},{117,316,350},{125,316,328},{133,313,340},{175,315,333},{250,315,333}};
    int[] draw(int[] pixels''').replace('a==18?490:458,131','a==18?510:492,124').replace('place(a==13?342:82,370,116,1)','place(351,435,107,1)')
p.write_text(s,encoding='utf8')
