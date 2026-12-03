package com.drivelink.runtime;
import java.nio.ByteBuffer;

/** RGB -> limited-range BT.601 YUV420, chroma averaged per 2x2 block. */
final class Yuv420 {
    private static int clip(int n){return Math.max(0,Math.min(255,n));}
    static int luma(int c){return clip(((66*((c>>16)&255)+129*((c>>8)&255)+25*(c&255)+128)>>8)+16);}
    static int u(int c){return clip(((-38*((c>>16)&255)-74*((c>>8)&255)+112*(c&255)+128)>>8)+128);}
    static int v(int c){return clip(((112*((c>>16)&255)-94*((c>>8)&255)-18*(c&255)+128)>>8)+128);}
    static void write(int[] argb,int w,int h,ByteBuffer y,int yr,int yp,
                      ByteBuffer u,int ur,int up,ByteBuffer v,int vr,int vp){
        if(w<2||h<2||(w&1)!=0||(h&1)!=0||(long)w*h!=argb.length)throw new IllegalArgumentException();
        check(y,w,h,yr,yp);check(u,w/2,h/2,ur,up);check(v,w/2,h/2,vr,vp);
        int y0=y.position(),u0=u.position(),v0=v.position();
        for(int row=0;row<h;row++)for(int col=0;col<w;col++)
            y.put(y0+row*yr+col*yp,(byte)luma(argb[row*w+col]));
        for(int row=0;row<h;row+=2)for(int col=0;col<w;col+=2){
            int a=argb[row*w+col],b=argb[row*w+col+1],c=argb[(row+1)*w+col],d=argb[(row+1)*w+col+1];
            u.put(u0+(row/2)*ur+(col/2)*up,(byte)((u(a)+u(b)+u(c)+u(d)+2)/4));
            v.put(v0+(row/2)*vr+(col/2)*vp,(byte)((v(a)+v(b)+v(c)+v(d)+2)/4));
        }
    }
    private static void check(ByteBuffer b,int w,int h,int row,int pixel){
        if(row<1||pixel<1||b.isReadOnly()||(long)(w-1)*pixel+1>row||
           (long)(h-1)*row+(long)(w-1)*pixel>=b.remaining())
            throw new IllegalArgumentException("invalid plane");
    }
}
