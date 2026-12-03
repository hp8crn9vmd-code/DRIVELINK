package com.drivelink.runtime;
import android.content.Context;
import android.graphics.Canvas;
import android.view.MotionEvent;
import android.view.View;

/** Real Android input on the app-owned view, never privileged input injection. */
final class LauncherView extends View {
    interface Selection{void select(int app);}
    private final CarFrameRenderer renderer;
    private final LauncherLayout.Gesture gesture=new LauncherLayout.Gesture();
    private final boolean ar;
    private final Selection selection;
    private LauncherLayout layout;
    private int enabled;
    LauncherView(Context c,boolean ar,Selection selection){
        super(c);this.ar=ar;this.selection=selection;renderer=new CarFrameRenderer(ar);
        // Equivalent accessible native buttons remain directly below this visual surface.
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        setClickable(true);
    }
    void enabledApps(int mask){if(enabled!=mask){gesture.cancel();enabled=mask;invalidate();}}
    @Override protected void onSizeChanged(int w,int h,int ow,int oh){
        gesture.cancel();layout=w>0&&h>0?new LauncherLayout(w,h,ar):null;
    }
    @Override protected void onDraw(Canvas c){super.onDraw(c);if(layout!=null)renderer.draw(c,layout,enabled,-1);}
    @Override public boolean onTouchEvent(MotionEvent e){
        if(layout==null)return false;
        int action=e.getActionMasked(),id=e.getPointerId(0),x=(int)Math.floor(e.getX()),y=(int)Math.floor(e.getY());
        if(e.getPointerCount()!=1){gesture.cancel();return true;}
        switch(action){
            case MotionEvent.ACTION_DOWN:
                gesture.down(layout,id,x,y);return true;
            case MotionEvent.ACTION_MOVE:
                gesture.move(layout,id,x,y);return true;
            case MotionEvent.ACTION_UP:
                int tile=gesture.up(layout,id,x,y);
                if(tile>=0&&(enabled&(1<<tile))!=0){performClick();selection.select(tile);}
                return true;
            default:gesture.cancel();return true;
        }
    }
    @Override public boolean performClick(){super.performClick();return true;}
    @Override protected void onDetachedFromWindow(){gesture.cancel();super.onDetachedFromWindow();}
}
