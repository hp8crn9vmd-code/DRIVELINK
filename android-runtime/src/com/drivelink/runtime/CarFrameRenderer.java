package com.drivelink.runtime;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;

/** Same native launcher pixels in local View and AVC encoder. */
final class CarFrameRenderer {
    private static final String[] EN={"Phone","WhatsApp","YouTube","Google Maps","Assistant"},
        AR={"الهاتف","واتساب","يوتيوب","الخرائط","المساعد"},
        ICONS={"☎","W","▶","⌖","●"};
    private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final boolean ar;
    CarFrameRenderer(boolean arabic){ar=arabic;}
    void draw(Bitmap image,int frame){draw(new Canvas(image),new LauncherLayout(image.getWidth(),image.getHeight(),ar),0,frame);}
    void draw(Canvas c,LauncherLayout l,int enabled,int frame){
        c.drawColor(0xff101820);
        AdaptiveGeometry g=l.viewport;
        c.save();c.translate(g.left,g.top);c.scale((float)g.width/l.logicalW,(float)g.height/l.logicalH);
        p.setTextAlign(Paint.Align.LEFT);
        p.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));p.setTextSize(42);p.setColor(0xff57d6c5);
        c.drawText("DRIVELINK",36,72,p);
        p.setTextSize(24);p.setColor(0xffbac8d3);c.drawText("Connect. Adapt. Resume.",36,113,p);
        for(int i=0;i<5;i++){
            float x=l.left(i),y=l.top(i),tw=l.tileWidth(),th=l.tileHeight();
            boolean allowed=(enabled&(1<<i))!=0;
            p.setColor(0xff1b2833);c.drawRoundRect(new RectF(x,y,x+tw,y+th),24,24,p);
            p.setTextAlign(ar?Paint.Align.RIGHT:Paint.Align.LEFT);float tx=ar?x+tw-24:x+24;
            p.setColor(allowed?0xff57d6c5:0xff879baa);p.setTextSize(42);c.drawText(ICONS[i],tx,y+60,p);
            p.setColor(0xfff4f7fa);p.setTextSize(30);c.drawText((ar?AR:EN)[i],tx,y+106,p);
            p.setColor(0xffbac8d3);p.setTextSize(20);
            c.drawText(allowed?(ar?"فتح على الهاتف":"Open on phone"):(ar?"غير مرتبط بالسيارة":"Not linked"),tx,y+140,p);
        }
        p.setTextAlign(Paint.Align.LEFT);p.setColor(0xffbac8d3);p.setTextSize(21);
        c.drawText(frame>=0?"LOCAL AVC  •  "+frame:(ar?"واجهة الهاتف فقط":"PHONE INTERFACE ONLY"),36,l.logicalH-34,p);
        c.restore();
    }
}
