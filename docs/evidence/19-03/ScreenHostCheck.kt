package com.drivelink.foundation.car

private val ratios=listOf(640 to 480,640 to 512,640 to 360,640 to 400,720 to 360,780 to 360,780 to 400,800 to 360,840 to 360,1280 to 360,480 to 480)
private fun grant(w:Int,h:Int,split:Boolean,r:Long=1):Grant {
    val canvas=Area(0,0,w,h)
    val band=h/6
    return if(split) Grant(1,r,canvas,Area(0,band,w,h-2*band),listOf(Area(0,0,w,band),Area(0,h-band,w,band)),true)
    else Grant(1,r,canvas,canvas,emptyList(),true)
}
fun main() {
    var ready=0; var small=0; var hits=0; var fit=0
    for((a,b) in ratios) for(swap in listOf(false,true)) for(scale in listOf(1,2)) for(split in listOf(false,true)) for(rtl in listOf(false,true)) for(font in listOf(100,150,200)) for(motion in Motion.values()) for(fresh in listOf(false,true)) {
        val g=grant((if(swap)b else a)*scale,(if(swap)a else b)*scale,split)
        val l=CarInterface.layout(1,1,g,false,motion,fresh,rtl,font)
        check(!l.realProjection && !l.realAppLaunch)
        if(l.status==LayoutStatus.TOO_SMALL) { small++; check(l.content==null && l.tiles.isEmpty()); continue }
        check(l.status==LayoutStatus.READY) { "$g $font ${l.status}" }; ready++
        val c=requireNotNull(l.content); val target=requireNotNull(AdaptiveViewport.target(font))
        check(g.permitted.contains(c) && g.reserved.none { it.overlaps(c) })
        check(l.tiles.map{it.app}==CarApp.values().toList())
        for((i,t) in l.tiles.withIndex()) {
            val r=t.bounds
            check(g.permitted.contains(r) && !r.overlaps(c) && r.w>=target && r.h>=target)
            check(g.reserved.none{it.overlaps(r)} && l.tiles.drop(i+1).none{it.bounds.overlaps(r)})
            val allowed=t.app!=CarApp.YOUTUBE || (motion==Motion.PARKED && fresh)
            check(t.previewEligible==allowed)
            val expected=if(allowed)t.app else null
            check(AdaptiveViewport.previewHit(l,r.x,r.y)==expected)
            check(AdaptiveViewport.previewHit(l,r.x+r.w-1,r.y+r.h-1)==expected)
            check(AdaptiveViewport.previewHit(l,r.x+r.w,r.y)==null)
            check(AdaptiveViewport.previewHit(l,r.x,r.y+r.h)==null)
            hits+=4
        }
        check(AdaptiveViewport.previewHit(l,c.x,c.y)==null)
        for(r in g.reserved) check(AdaptiveViewport.previewHit(l,r.x,r.y)==null)
    }
    check(ready+small==3168 && ready>0 && small>0)
    for((a,b) in ratios) for((c,d) in ratios) for(s in listOf(false,true)) for(t in listOf(false,true)) {
        val w=if(s)b else a; val h=if(s)a else b
        val box=Area(13,21,if(t)d else c,if(t)c else d)
        val r=requireNotNull(LandscapeLayout.fit(w,h,box))
        check(box.contains(r) && (r.w==box.w || r.h==box.h))
        check(kotlin.math.abs(r.w.toLong()*h-r.h.toLong()*w)<maxOf(w,h))
        check(kotlin.math.abs(2*(r.x-box.x)+r.w-box.w)<=1 && kotlin.math.abs(2*(r.y-box.y)+r.h-box.h)<=1)
        fit++
    }
    check(fit==484)
    val owner=PortraitLayoutOwner(); check(owner.attach(1))
    var prior:Grant?=null
    repeat(1000) { i ->
        val g=if(i%2==0)grant(360,800,true,i+1L) else grant(800,360,true,i+1L)
        check(owner.update(g)); prior?.let{check(!owner.matchesCurrentGrant(it) && !owner.update(it))}
        val l=owner.layout(Motion.UNKNOWN,false,i%2==0)
        check(l.status==LayoutStatus.READY && g.permitted.contains(requireNotNull(l.content)))
        check(l.tiles.all{g.permitted.contains(it.bounds)} && !l.tiles.single{it.app==CarApp.YOUTUBE}.previewEligible)
        prior=g
    }
    val g=grant(640,480,true,1001)
    val exact=g.copy(reserved=List(32){g.reserved.first()}); check(owner.update(exact)); check(owner.layout(Motion.UNKNOWN,false,false).status==LayoutStatus.READY)
    val oversized=object:AbstractList<Area>() { override val size=33; override fun get(index:Int):Area=error("traversed oversized input") }
    val invalid=g.copy(revision=1002,reserved=oversized)
    check(CarInterface.layout(1,1002,invalid,false,Motion.UNKNOWN,false,false).status==LayoutStatus.INVALID)
    check(owner.update(invalid) && !owner.matchesCurrentGrant(exact) && !owner.matchesCurrentGrant(invalid))
    check(owner.layout(Motion.PARKED,true,false).status==LayoutStatus.NO_GRANT && !owner.update(exact) && !owner.update(invalid))
    check(owner.update(g.copy(revision=1003)) && owner.layout(Motion.UNKNOWN,false,false).status==LayoutStatus.READY)
    check(owner.detach(1) && owner.layout(Motion.PARKED,true,false).status==LayoutStatus.NO_GRANT)
    println("PASS layouts=${ready+small} ready=$ready too_small=$small fit=$fit tile_boundary_assertions=$hits revision_cycles=1000 reservation_limit=32/33")
}
