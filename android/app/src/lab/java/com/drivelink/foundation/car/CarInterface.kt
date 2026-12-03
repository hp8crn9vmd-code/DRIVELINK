package com.drivelink.foundation.car

import com.drivelink.foundation.design.VisualIdentity
import java.util.Locale

internal enum class CarApp { PHONE, WHATSAPP, YOUTUBE, MAPS, ASSISTANT }
internal enum class Motion { UNKNOWN, MOVING, PARKED }
internal enum class LayoutStatus { READY, NO_GRANT, STALE, OEM_ACTIVE, INVALID, TOO_SMALL }
internal data class Area(val x:Int,val y:Int,val w:Int,val h:Int) {
    fun valid() = x in 0..8192 && y in 0..8192 && w in 1..8192 && h in 1..8192 &&
        x.toLong()+w<=8192 && y.toLong()+h<=8192
    fun contains(other:Area) = other.valid() && valid() && other.x>=x && other.y>=y &&
        other.x.toLong()+other.w<=x.toLong()+w && other.y.toLong()+other.h<=y.toLong()+h
    fun overlaps(other:Area) = x.toLong()<other.x.toLong()+other.w && other.x.toLong()<x.toLong()+w &&
        y.toLong()<other.y.toLong()+other.h && other.y.toLong()<y.toLong()+h
}
internal data class Grant(val generation:Long,val revision:Long,val canvas:Area,val permitted:Area,
    val reserved:List<Area>,val reservationsKnown:Boolean)
internal data class Tile(val app:CarApp,val bounds:Area,val previewEligible:Boolean)
internal data class CarLayout(val status:LayoutStatus,val content:Area?=null,val tiles:List<Tile> = emptyList(),val rail:Rail=Rail.BOTTOM) {
    val realAppLaunch:Boolean get()=false
    val realProjection:Boolean get()=false
}

// Synthetic coordinates in logical dp, not measured receiver pixels or actual touch grants.
internal object CarInterface {
    const val MAX_RESERVED_REGIONS=32 // LAB budget, not a receiver capability claim
    fun layout(generation:Long,revision:Long,grant:Grant?,oemActive:Boolean,
        motion:Motion,parkedFresh:Boolean,rtl:Boolean,fontPercent:Int=100):CarLayout {
        if(oemActive) return CarLayout(LayoutStatus.OEM_ACTIVE)
        if(grant==null || !grant.reservationsKnown) return CarLayout(LayoutStatus.NO_GRANT)
        if(generation<=0 || revision<=0 || grant.generation!=generation || grant.revision!=revision)
            return CarLayout(LayoutStatus.STALE)
        val a=grant.permitted
        if(grant.reserved.size>MAX_RESERVED_REGIONS || !grant.canvas.valid() || !grant.canvas.contains(a) ||
            grant.reserved.any { !grant.canvas.contains(it) || a.overlaps(it) })
            return CarLayout(LayoutStatus.INVALID)
        val target=AdaptiveViewport.target(fontPercent) ?: return CarLayout(LayoutStatus.INVALID)
        LandscapeLayout.side(a,motion,parkedFresh,rtl,target)?.let { return it }
        val gap=8
        val cols=minOf(5,(a.w-gap)/(target+gap))
        if(cols<1) return CarLayout(LayoutStatus.TOO_SMALL)
        val rows=(CarApp.values().size+cols-1)/cols
        val rail=rows*target+(rows+1)*gap
        val contentHeight=a.h-rail-2*gap
        if(contentHeight<target) return CarLayout(LayoutStatus.TOO_SMALL)
        val content=Area(a.x+gap,a.y+gap,a.w-2*gap,contentHeight)
        val width=(a.w-(cols+1)*gap)/cols
        val tiles=CarApp.values().mapIndexed { index,app ->
            val col=index%cols
            val x=if(rtl) a.x+a.w-gap-width-col*(width+gap) else a.x+gap+col*(width+gap)
            val y=a.y+a.h-rail+gap+(index/cols)*(target+gap)
            Tile(app,Area(x,y,width,target),app!=CarApp.YOUTUBE || (motion==Motion.PARKED && parkedFresh))
        }
        if(!a.contains(content) || tiles.any { !a.contains(it.bounds) || it.bounds.overlaps(content) ||
                it.bounds.w<target || it.bounds.h<target } ||
            tiles.indices.any { i -> tiles.drop(i+1).any { tiles[i].bounds.overlaps(it.bounds) } })
            return CarLayout(LayoutStatus.INVALID)
        return CarLayout(LayoutStatus.READY,content,tiles)
    }
    fun label(app:CarApp,locale:Locale):String {
        val ar=VisualIdentity.direction(locale)==VisualIdentity.Direction.RTL
        return when(app) {
            CarApp.PHONE -> if(ar) "الهاتف" else "Phone"
            CarApp.WHATSAPP -> if(ar) "واتساب" else "WhatsApp"
            CarApp.YOUTUBE -> if(ar) "يوتيوب" else "YouTube"
            CarApp.MAPS -> if(ar) "خرائط Google" else "Google Maps"
            CarApp.ASSISTANT -> if(ar) "مساعد Google" else "Google Assistant"
        }
    }
}
internal enum class ScreenFixture(val canvas:Area,val grant:Area,val reserved:List<Area> = emptyList()) {
    PORTRAIT(Area(0,0,360,800),Area(0,0,360,800)),
    LANDSCAPE(Area(0,0,800,360),Area(0,0,800,360)),
    SQUARE(Area(0,0,480,480),Area(0,0,480,480)),
    ULTRAWIDE(Area(0,0,960,320),Area(0,0,960,320)),
    SPLIT(Area(0,0,480,900),Area(0,150,480,600),listOf(Area(0,0,480,150),Area(0,750,480,150))),
    HONDA_NARROW_FIXTURE(Area(0,0,360,800),Area(0,120,360,560),listOf(Area(0,0,360,120),Area(0,680,360,120))),
    HONDA_TALL_FIXTURE(Area(0,0,540,1080),Area(0,180,540,720),listOf(Area(0,0,540,180),Area(0,900,540,180))),
    PORTRAIT_FULL_GRANT_FIXTURE(Area(0,0,540,1080),Area(0,0,540,1080)),
    LANDSCAPE_4_3(Area(0,0,640,480),Area(0,0,640,480)),
    LANDSCAPE_16_9(Area(0,0,800,450),Area(0,0,800,450)),
    LANDSCAPE_16_10(Area(0,0,800,500),Area(0,0,800,500)),
    LANDSCAPE_21_9(Area(0,0,840,360),Area(0,0,840,360)),
    LANDSCAPE_32_9(Area(0,0,1280,360),Area(0,0,1280,360));
    fun evidence()=Grant(1,1,canvas,grant,reserved,true)
}
