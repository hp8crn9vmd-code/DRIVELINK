package com.drivelink.foundation.car

import org.junit.Assert.*
import org.junit.Test

class ScreenMatrixTest {
    // Logical LAB dp dimensions, not measured receiver pixel resolutions.
    private val ratios=listOf(640 to 480,640 to 512,640 to 360,640 to 400,
        720 to 360,780 to 360,780 to 400,800 to 360,840 to 360,1280 to 360,480 to 480)

    private fun grant(w:Int,h:Int,split:Boolean,g:Long=1,r:Long=1):Grant {
        val canvas=Area(0,0,w,h)
        val band=h/6
        return if(split) Grant(g,r,canvas,Area(0,band,w,h-2*band),
            listOf(Area(0,0,w,band),Area(0,h-band,w,band)),true)
        else Grant(g,r,canvas,canvas,emptyList(),true)
    }

    @Test fun matrixOfRatiosSizesDirectionsSplitFontAndMotion() {
        var count=0
        var ready=0
        var small=0
        for((a,b) in ratios) for(swap in listOf(false,true))
            for(multiplier in listOf(1,2)) for(split in listOf(false,true))
                for(rtl in listOf(false,true)) for(font in listOf(100,150,200))
                    for(motion in Motion.values()) for(fresh in listOf(false,true)) {
                        count++
                        val w=(if(swap)b else a)*multiplier
                        val h=(if(swap)a else b)*multiplier
                        val g=grant(w,h,split)
                        val result=CarInterface.layout(1,1,g,false,motion,fresh,rtl,font)
                        assertFalse(result.realProjection || result.realAppLaunch)
                        if(result.status!=LayoutStatus.READY) {
                            small++
                            assertEquals(LayoutStatus.TOO_SMALL,result.status)
                            assertNull(result.content)
                            assertTrue(result.tiles.isEmpty())
                            assertNull(AdaptiveViewport.previewHit(result,w/2,h/2))
                            continue
                        }
                        ready++
                        val content=requireNotNull(result.content)
                        val target=requireNotNull(AdaptiveViewport.target(font))
                        assertTrue(g.permitted.contains(content))
                        assertFalse(g.reserved.any { it.overlaps(content) })
                        assertEquals(CarApp.values().toList(),result.tiles.map { it.app })
                        for((i,t) in result.tiles.withIndex()) {
                            val rect=t.bounds
                            assertTrue(g.permitted.contains(rect))
                            assertTrue(rect.w>=target && rect.h>=target)
                            assertFalse(rect.overlaps(content))
                            assertFalse(g.reserved.any { it.overlaps(rect) })
                            assertFalse(result.tiles.drop(i+1).any { it.bounds.overlaps(rect) })
                            val eligible=t.app!=CarApp.YOUTUBE || (motion==Motion.PARKED && fresh)
                            assertEquals(eligible,t.previewEligible)
                            val expected=if(eligible)t.app else null
                            assertEquals(expected,AdaptiveViewport.previewHit(result,rect.x,rect.y))
                            assertEquals(expected,AdaptiveViewport.previewHit(result,rect.x+rect.w-1,rect.y+rect.h-1))
                            assertNull(AdaptiveViewport.previewHit(result,rect.x+rect.w,rect.y))
                            assertNull(AdaptiveViewport.previewHit(result,rect.x,rect.y+rect.h))
                        }
                        assertNull(AdaptiveViewport.previewHit(result,content.x,content.y))
                        for(oem in g.reserved) assertNull(AdaptiveViewport.previewHit(result,oem.x,oem.y))
                    }
        assertEquals(3168,count)
        assertEquals(count,ready+small)
        assertTrue(ready>0 && small>0)
    }

    @Test fun fitMatrixPreservesAspectAndHalfPixelCentering() {
        var count=0
        for((a,b) in ratios) for((c,d) in ratios)
            for(swapSource in listOf(false,true)) for(swapBox in listOf(false,true)) {
                val w=if(swapSource)b else a
                val h=if(swapSource)a else b
                val box=Area(13,21,if(swapBox)d else c,if(swapBox)c else d)
                val result=requireNotNull(LandscapeLayout.fit(w,h,box))
                assertTrue(box.contains(result))
                assertTrue(result.w==box.w || result.h==box.h)
                assertTrue(kotlin.math.abs(result.w.toLong()*h-result.h.toLong()*w)<maxOf(w,h))
                assertTrue(kotlin.math.abs(2*(result.x-box.x)+result.w-box.w)<=1)
                assertTrue(kotlin.math.abs(2*(result.y-box.y)+result.h-box.h)<=1)
                count++
            }
        assertEquals(484,count)
    }

    @Test fun oversizedReservationsRevokeOldGrantWithoutTraversingInput() {
        val g=grant(640,480,true)
        val owner=PortraitLayoutOwner()
        assertTrue(owner.attach(1))
        val exact=g.copy(reserved=List(32) { g.reserved.first() })
        assertTrue(owner.update(exact))
        assertEquals(LayoutStatus.READY,owner.layout(Motion.UNKNOWN,false,false).status)
        val oversized=object:AbstractList<Area>() {
            override val size=33
            override fun get(index:Int):Area=error("oversized list must not be traversed")
        }
        val invalid=g.copy(revision=2,reserved=oversized)
        assertEquals(LayoutStatus.INVALID,CarInterface.layout(1,2,invalid,false,Motion.UNKNOWN,false,false).status)
        assertTrue(owner.update(invalid))
        assertFalse(owner.matchesCurrentGrant(exact))
        assertFalse(owner.matchesCurrentGrant(invalid))
        val cleared=owner.layout(Motion.PARKED,true,false)
        assertEquals(LayoutStatus.NO_GRANT,cleared.status)
        assertTrue(cleared.tiles.isEmpty())
        assertNull(AdaptiveViewport.previewHit(cleared,320,240))
        assertFalse(owner.update(exact))
        assertFalse(owner.update(invalid))
        assertTrue(owner.update(g.copy(revision=3)))
        assertEquals(LayoutStatus.READY,owner.layout(Motion.UNKNOWN,false,false).status)
    }

    @Test fun orientationAndRevisionCyclesRetireOldGeometry() {
        val owner=PortraitLayoutOwner()
        assertTrue(owner.attach(1))
        var prior:Grant?=null
        repeat(1000) { index ->
            val g=if(index%2==0)grant(360,800,true,r=index+1L)
                else grant(800,360,true,r=index+1L)
            assertTrue(owner.update(g))
            prior?.let {
                assertFalse(owner.matchesCurrentGrant(it))
                assertFalse(owner.update(it))
            }
            val v=owner.layout(Motion.UNKNOWN,false,index%2==0)
            assertEquals(LayoutStatus.READY,v.status)
            assertTrue(g.permitted.contains(requireNotNull(v.content)))
            assertTrue(v.tiles.all { g.permitted.contains(it.bounds) })
            assertFalse(v.tiles.single { it.app==CarApp.YOUTUBE }.previewEligible)
            prior=g
        }
        assertTrue(owner.detach(1))
        assertFalse(owner.matchesCurrentGrant(requireNotNull(prior)))
        assertEquals(LayoutStatus.NO_GRANT,owner.layout(Motion.PARKED,true,false).status)
    }
}
