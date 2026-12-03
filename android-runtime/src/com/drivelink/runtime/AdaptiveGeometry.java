package com.drivelink.runtime;

/** Fit app-owned content within explicitly supplied viewport. Never invent a grant. */
final class AdaptiveGeometry {
    final int left,top,width,height;
    private AdaptiveGeometry(int l,int t,int w,int h){left=l;top=t;width=w;height=h;}
    static AdaptiveGeometry fit(int x,int y,int w,int h,int logicalW,int logicalH){
        if(x<0||y<0||w<1||h<1||logicalW<1||logicalH<1||
           (long)x+w>Integer.MAX_VALUE||(long)y+h>Integer.MAX_VALUE)
            throw new IllegalArgumentException("invalid viewport");
        int cw=w,ch=h;
        if((long)w*logicalH>(long)h*logicalW)cw=(int)((long)h*logicalW/logicalH);
        else ch=(int)((long)w*logicalH/logicalW);
        if(cw<1||ch<1)throw new IllegalArgumentException("viewport too small");
        return new AdaptiveGeometry(x+(w-cw)/2,y+(h-ch)/2,cw,ch);
    }
    int[] map(int x,int y,int logicalW,int logicalH){
        if(logicalW<1||logicalH<1||x<left||y<top||
           (long)x>=((long)left+width)||(long)y>=((long)top+height))return null;
        return new int[]{(int)(((2L*(x-left)+1)*logicalW)/(2L*width)),
                         (int)(((2L*(y-top)+1)*logicalH)/(2L*height))};
    }
}
