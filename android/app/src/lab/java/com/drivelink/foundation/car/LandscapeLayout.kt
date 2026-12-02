package com.drivelink.foundation.car

import com.drivelink.foundation.design.VisualIdentity

internal enum class Rail { BOTTOM, START }
internal data class PreviewSelection(val preferred:CarApp=CarApp.MAPS) {
    // A preference is not a launch request or permission; policy is rechecked on every render.
    fun visible(layout:CarLayout):CarApp? =
        layout.tiles.firstOrNull { it.app==preferred && it.previewEligible }?.app
}
internal object LandscapeLayout {
    // One side rail when it fits. A bottom rail remains the fallback for short screens.
    fun side(area:Area,motion:Motion,fresh:Boolean,rtl:Boolean):CarLayout? {
        val gap=8
        val target=VisualIdentity.roadTouchDp
        val apps=CarApp.values()
        if(area.w<=area.h || area.h<apps.size*target+(apps.size+1)*gap ||
            area.w<2*target+3*gap) return null
        val x=if(rtl) area.x+area.w-gap-target else area.x+gap
        val content=Area(if(rtl) area.x+gap else x+target+gap,area.y+gap,
            area.w-target-3*gap,area.h-2*gap)
        val tiles=apps.mapIndexed { i,app ->
            Tile(app,Area(x,area.y+gap+i*(target+gap),target,target),
                app!=CarApp.YOUTUBE || (motion==Motion.PARKED && fresh))
        }
        if(!area.contains(content) || tiles.any { !area.contains(it.bounds) || content.overlaps(it.bounds) })
            return null
        return CarLayout(LayoutStatus.READY,content,tiles,Rail.START)
    }
    // Integer fit-inside: preserve aspect ratio up to subpixel rounding, never crop/stretch.
    fun fit(sourceW:Int,sourceH:Int,box:Area):Area? {
        if(sourceW !in 1..8192 || sourceH !in 1..8192 || !box.valid()) return null
        val widthLimited=box.w.toLong()*sourceH<=box.h.toLong()*sourceW
        val w=if(widthLimited) box.w else (box.h.toLong()*sourceW/sourceH).toInt()
        val h=if(widthLimited) (box.w.toLong()*sourceH/sourceW).toInt() else box.h
        if(w<1 || h<1) return null
        return Area(box.x+(box.w-w)/2,box.y+(box.h-h)/2,w,h)
    }
}
