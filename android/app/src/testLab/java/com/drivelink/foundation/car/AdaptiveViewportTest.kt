package com.drivelink.foundation.car

import org.junit.Assert.*
import org.junit.Test

class AdaptiveViewportTest {
    @Test fun scaledTargetsAndFallbackAcrossAllFixtures() {
        for(f in ScreenFixture.values()) for(scale in listOf(50,100,125,150,200))
            for(rtl in listOf(false,true)) {
                val result=CarInterface.layout(1,1,f.evidence(),false,Motion.UNKNOWN,false,rtl,scale)
                if(result.status==LayoutStatus.READY) {
                    val target=requireNotNull(AdaptiveViewport.target(scale))
                    assertEquals(5,result.tiles.size)
                    val content=requireNotNull(result.content)
                    assertTrue(f.grant.contains(content))
                    for(t in result.tiles) {
                        assertTrue(t.bounds.w>=target && t.bounds.h>=target)
                        assertTrue(f.grant.contains(t.bounds))
                        assertFalse(t.bounds.overlaps(content))
                        assertFalse(f.reserved.any { it.overlaps(t.bounds) })
                    }
                    for(i in result.tiles.indices) for(j in i+1 until result.tiles.size)
                        assertFalse(result.tiles[i].bounds.overlaps(result.tiles[j].bounds))
                } else {
                    assertEquals(LayoutStatus.TOO_SMALL,result.status)
                    assertNull(result.content)
                    assertTrue(result.tiles.isEmpty())
                }
            }
    }

    @Test fun unknownAreaAndUnsupportedFontFailClosed() {
        val g=ScreenFixture.SPLIT.evidence()
        val unknown=CarInterface.layout(1,1,g.copy(reservationsKnown=false),false,Motion.PARKED,true,false,150)
        assertEquals(LayoutStatus.NO_GRANT,unknown.status)
        assertNull(AdaptiveViewport.previewHit(unknown,100,200))
        for(scale in listOf(Int.MIN_VALUE,0,49,201,Int.MAX_VALUE)) {
            assertNull(AdaptiveViewport.target(scale))
            val v=CarInterface.layout(1,1,g,false,Motion.PARKED,true,false,scale)
            assertEquals(LayoutStatus.INVALID,v.status)
            assertTrue(v.tiles.isEmpty())
        }
    }

    @Test fun hitBoundariesAreHalfOpenAndBlockedVideoCannotBeSelected() {
        for(rtl in listOf(false,true)) {
            val v=CarInterface.layout(1,1,ScreenFixture.SPLIT.evidence(),false,Motion.UNKNOWN,false,rtl)
            for(t in v.tiles) {
                val a=t.bounds
                val expected=if(t.app==CarApp.YOUTUBE) null else t.app
                assertEquals(expected,AdaptiveViewport.previewHit(v,a.x,a.y))
                assertEquals(expected,AdaptiveViewport.previewHit(v,a.x+a.w-1,a.y+a.h-1))
                assertNull(AdaptiveViewport.previewHit(v,a.x+a.w,a.y))
                assertNull(AdaptiveViewport.previewHit(v,a.x,a.y+a.h))
            }
            assertNull(AdaptiveViewport.previewHit(v,0,0))
            assertNull(AdaptiveViewport.previewHit(v,Int.MAX_VALUE,Int.MIN_VALUE))
        }
    }

    @Test fun cacheIncludesFontAndInvalidEvidenceDiscardsOldLayout() {
        val owner=PortraitLayoutOwner()
        owner.attach(1)
        val g=ScreenFixture.SQUARE.evidence()
        owner.update(g)
        val a=owner.layout(Motion.UNKNOWN,false,false,100)
        assertSame(a,owner.layout(Motion.UNKNOWN,false,false,100))
        val b=owner.layout(Motion.UNKNOWN,false,false,150)
        assertNotSame(a,b)
        assertSame(b,owner.layout(Motion.UNKNOWN,false,false,150))
        owner.update(g.copy(revision=2,reservationsKnown=false))
        assertEquals(LayoutStatus.NO_GRANT,owner.layout(Motion.UNKNOWN,false,false,100).status)
    }
}
