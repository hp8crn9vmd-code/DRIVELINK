package com.drivelink.foundation.car

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.view.View
import com.drivelink.foundation.design.VisualIdentity

// A noninteractive, scaled diagram on the phone, never a receiver surface.
internal class CarDiagram(context:Context,private val palette:VisualIdentity.Palette):View(context) {
    private val paint=Paint(Paint.ANTI_ALIAS_FLAG)
    private var fixture=ScreenFixture.PORTRAIT
    private var layout=CarLayout(LayoutStatus.NO_GRANT)
    private var selected:CarApp?=null
    private val rect=RectF()
    fun update(f:ScreenFixture,v:CarLayout,description:String,visible:CarApp?=null) {
        fixture=f
        layout=v
        selected=visible
        contentDescription=description
        invalidate()
    }
    override fun onDraw(canvas:Canvas) {
        super.onDraw(canvas)
        if(width<=0 || height<=0) return
        val area=fixture.canvas
        val scale=minOf(width.toFloat()/area.w,height.toFloat()/area.h)
        val dx=(width-area.w*scale)/2
        val dy=(height-area.h*scale)/2
        fun draw(r:Area,rgb:Int) {
            paint.color=rgb or Color.BLACK
            rect.set(dx+r.x*scale,dy+r.y*scale,dx+(r.x+r.w)*scale,dy+(r.y+r.h)*scale)
            canvas.drawRect(rect,paint)
        }
        draw(area,palette.outline)
        if(layout.status!=LayoutStatus.READY) return
        draw(fixture.grant,palette.background)
        layout.content?.let {
            draw(it,palette.surface)
            if(selected!=null) LandscapeLayout.fit(16,9,it)?.let { frame -> draw(frame,palette.background) }
        }
        for(t in layout.tiles) {
            draw(t.bounds,if(t.previewEligible) palette.accent else palette.error)
            paint.color=(if(t.previewEligible) palette.onAccent else UsabilityContract.blockedInk(palette)) or Color.BLACK
            paint.textAlign=Paint.Align.CENTER
            paint.textSize=minOf(t.bounds.w,t.bounds.h)*scale*0.45f
            canvas.drawText((t.app.ordinal+1).toString(),dx+(t.bounds.x+t.bounds.w/2f)*scale,
                dy+(t.bounds.y+t.bounds.h/2f)*scale-(paint.ascent()+paint.descent())/2,paint)
        }
    }
}
