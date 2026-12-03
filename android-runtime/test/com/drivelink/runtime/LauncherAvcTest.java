package com.drivelink.runtime;
import java.nio.ByteBuffer;
import java.io.IOException;
import java.util.Arrays;
public final class LauncherAvcTest {
    static void check(boolean b){if(!b)throw new AssertionError();}
    public static void main(String[] args)throws Exception{
        for(int[] size:new int[][]{{720,1280},{1280,720},{1000,1000},{3200,900}})
            for(boolean rtl:new boolean[]{false,true}){
                LauncherLayout l=new LauncherLayout(size[0],size[1],rtl);
                for(int i=0;i<5;i++){
                    int x=l.viewport.left+(int)((long)(l.left(i)+l.tileWidth()/2)*l.viewport.width/l.logicalW);
                    int y=l.viewport.top+(int)((long)(l.top(i)+l.tileHeight()/2)*l.viewport.height/l.logicalH);
                    check(l.hit(x,y)==i);
                    LauncherLayout.Gesture g=new LauncherLayout.Gesture();g.down(l,1,x,y);
                    check(g.up(l,1,x,y)==i);
                    g.down(l,1,x,y);g.move(l,1,-1,-1);check(g.up(l,1,x,y)==-1);
                    g.down(l,1,x,y);check(g.up(l,2,x,y)==-1);
                }
            }
        AvcStream s=new AvcStream();
        byte[] config={0,0,0,1,103,1,0,0,1,104,2};
        check(s.normalize(ByteBuffer.wrap(config),0,config.length,true)==null);
        byte[] idr={0,0,0,2,101,5};
        byte[] normalized=s.normalize(ByteBuffer.wrap(idr),0,idr.length,false);
        check(Arrays.equals(normalized,new byte[]{0,0,0,1,103,1,0,0,0,1,104,2,0,0,0,1,101,5}));
        byte[] delta={0,0,1,65,9};
        check(Arrays.equals(s.normalize(ByteBuffer.wrap(delta),0,delta.length,false),new byte[]{0,0,0,1,65,9}));
        s.clear();
        try{s.normalize(ByteBuffer.wrap(idr),0,idr.length,false);throw new AssertionError();}catch(IOException expected){}
        byte[] malformed={0,0,0,9,101};
        try{s.normalize(ByteBuffer.wrap(malformed),0,malformed.length,false);throw new AssertionError();}catch(IOException expected){}
        System.out.println("Shared launcher geometry, pointer isolation and AVC access units PASS");
    }
}
