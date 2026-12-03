package com.drivelink.runtime;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;

/** Native app-owned car launcher; no external screen capture or third-party content. */
final class CarFrameRenderer {
    static final String[] APPS={"Phone","WhatsApp","YouTube","Google Maps","Assistant"};
    private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final boolean ar;
    CarFrameRenderer(boolean arabic){ar=arabic;}
    void draw(Bitmap image,int frame){
        Canvas c=new Canvas(image);
        int w=image.getWidth(),h=image.getHeight();
        c.drawColor(0xff101820);
        boolean portrait=h>=w;int lw=portrait?720:1280,lh=portrait?1280:720;
        AdaptiveGeometry g=AdaptiveGeometry.fit(0,0,w,h,lw,lh);
        c.save();c.translate(g.left,g.top);c.scale((float)g.width/lw,(float)g.height/lh);
        p.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));p.setTextSize(42);p.setColor(0xff57d6c5);
        c.drawText("DRIVELINK",36,72,p);
        p.setTextSize(24);p.setColor(0xffbac8d3);c.drawText("Connect. Adapt. Resume.",36,113,p);
        int cols=portrait?2:3,rows=(5+cols-1)/cols;float gap=20,tw=(lw-72-gap*(cols-1))/cols,th=(lh-265-gap*(rows-1))/rows;
        String[] labels=ar?new String[]{"الهاتف","واتساب","يوتيوب","الخرائط","المساعد"}:APPS;
        for(int i=0;i<5;i++){
            int col=i%cols,row=i/cols;
            float x=36+col*(tw+gap),y=155+row*(th+gap);
            p.setColor(0xff1b2833);c.drawRoundRect(new RectF(x,y,x+tw,y+th),24,24,p);
            p.setColor(0xff57d6c5);p.setTextSize(42);c.drawText(new String[]{"☎","W","▶","⌖","●"}[i],x+24,y+65,p);
            p.setColor(0xfff4f7fa);p.setTextSize(30);c.drawText(labels[i],x+24,y+112,p);
            p.setColor(0xffbac8d3);p.setTextSize(20);c.drawText(ar?"غير مرتبط بالسيارة":"Not linked",x+24,y+148,p);
        }
        p.setColor(0xffbac8d3);p.setTextSize(21);c.drawText("LOCAL ENCODER  •  "+frame,36,lh-34,p);
        c.restore();
    }
}
