package com.drivelink.runtime;
import java.nio.ByteBuffer;
public final class VideoContractTest {
    static void check(boolean b){if(!b)throw new AssertionError();}
    public static void main(String[] args){
        for(int[] s:new int[][]{{720,1280},{1280,720},{1000,1000},{3200,900},{900,1600},{800,600}}){
            AdaptiveGeometry g=AdaptiveGeometry.fit(10,20,s[0],s[1],160,90);
            check(g.left>=10&&g.top>=20&&g.left+g.width<=10+s[0]&&g.top+g.height<=20+s[1]);
            check(g.map(g.left-1,g.top,160,90)==null);
            check(g.map(g.left+g.width,g.top,160,90)==null);
            int[] p=g.map(g.left+g.width-1,g.top+g.height-1,160,90);
            check(p[0]>=0&&p[0]<160&&p[1]>=0&&p[1]<90);
        }
        AdaptiveGeometry g=AdaptiveGeometry.fit(0,0,100,200,100,100);
        check(g.top==50&&g.height==100&&g.width==100);
        check(Yuv420.luma(0xff000000)==16&&Yuv420.luma(0xffffffff)==235);
        check(Yuv420.u(0xff000000)==128&&Yuv420.v(0xffffffff)==128);
        ByteBuffer y=ByteBuffer.allocate(8),u=ByteBuffer.allocate(2),v=ByteBuffer.allocate(2);
        Yuv420.write(new int[]{0xff000000,0xffffffff,0xff000000,0xffffffff},2,2,y,4,1,u,2,1,v,2,1);
        check((y.get(0)&255)==16&&(y.get(1)&255)==235&&(y.get(4)&255)==16&&(y.get(5)&255)==235);
        check((u.get(0)&255)==128&&(v.get(0)&255)==128);
        try{Yuv420.write(new int[4],2,2,ByteBuffer.allocate(1),2,1,u,2,1,v,2,1);throw new AssertionError();}
        catch(IllegalArgumentException expected){}
        System.out.println("Adaptive geometry and YUV420 stride/bounds tests PASS");
    }
}
