package com.drivelink.runtime;

/** One geometry source for actual renderer and app-owned pointer interaction. */
final class LauncherLayout {
    final AdaptiveGeometry viewport;
    final int logicalW,logicalH,cols,rows;
    final boolean rtl;
    LauncherLayout(int width,int height,boolean rtl){
        boolean portrait=height>=width;
        logicalW=portrait?720:1280;logicalH=portrait?1280:720;
        cols=portrait?2:3;rows=(5+cols-1)/cols;this.rtl=rtl;
        viewport=AdaptiveGeometry.fit(0,0,width,height,logicalW,logicalH);
    }
    int tileWidth(){return (logicalW-72-20*(cols-1))/cols;}
    int tileHeight(){return (logicalH-265-20*(rows-1))/rows;}
    int left(int index){int col=index%cols;if(rtl)col=cols-1-col;return 36+col*(tileWidth()+20);}
    int top(int index){return 155+(index/cols)*(tileHeight()+20);}
    int hit(int x,int y){
        int[] p=viewport.map(x,y,logicalW,logicalH);
        if(p==null)return -1;
        for(int i=0;i<5;i++)if(p[0]>=left(i)&&p[0]<left(i)+tileWidth()
                &&p[1]>=top(i)&&p[1]<top(i)+tileHeight())return i;
        return -1;
    }
    /** One contact, same tile on release; move outside cancels until fresh DOWN. */
    static final class Gesture {
        private int tile=-1,pointer=-1;
        void down(LauncherLayout l,int id,int x,int y){cancel();if(id<0)return;tile=l.hit(x,y);pointer=tile>=0?id:-1;}
        void move(LauncherLayout l,int id,int x,int y){if(pointer!=id||tile!=l.hit(x,y))cancel();}
        int up(LauncherLayout l,int id,int x,int y){int r=pointer==id&&tile==l.hit(x,y)?tile:-1;cancel();return r;}
        void cancel(){tile=pointer=-1;}
    }
}
