package com.drivelink.foundation.car

import org.junit.Assert.*
import org.junit.Test

class PortraitLayoutOwnerTest {
    private fun grant(g:Long,r:Long,w:Int=480,h:Int=900)=
        Grant(g,r,Area(0,0,w,h),Area(0,120,w,h-240),
            listOf(Area(0,0,w,120),Area(0,h-120,w,120)),true)

    @Test fun portraitRatiosAndRtlRespectExplicitAreas() {
        for((w,h) in listOf(320 to 640,360 to 640,360 to 780,360 to 800,480 to 900,540 to 1080))
            for(rtl in listOf(false,true)) {
                val g=grant(1,1,w,h)
                val owner=PortraitLayoutOwner()
                assertTrue(owner.attach(1))
                assertTrue(owner.update(g))
                val v=owner.layout(Motion.UNKNOWN,false,rtl)
                assertEquals(LayoutStatus.READY,v.status)
                assertTrue(g.permitted.contains(requireNotNull(v.content)))
                assertEquals(5,v.tiles.size)
                assertTrue(v.tiles.all { g.permitted.contains(it.bounds) && it.bounds.w>=64 && it.bounds.h>=64 })
                assertTrue(v.tiles.none { t -> g.reserved.any { it.overlaps(t.bounds) } })
                assertFalse(v.tiles.single { it.app==CarApp.YOUTUBE }.previewEligible)
            }
    }
    @Test fun oemReleaseNeedsNewRevisionAndReconnectNeedsNewGeneration() {
        val o=PortraitLayoutOwner()
        assertTrue(o.attach(1))
        assertTrue(o.update(grant(1,1)))
        assertTrue(o.setOem(true))
        assertEquals(LayoutStatus.OEM_ACTIVE,o.layout(Motion.PARKED,true,false).status)
        assertFalse(o.update(grant(1,2)))
        assertTrue(o.setOem(false))
        assertEquals(LayoutStatus.NO_GRANT,o.layout(Motion.PARKED,true,false).status)
        assertFalse(o.update(grant(1,1)))
        assertFalse(o.update(grant(1,2)))
        assertTrue(o.update(grant(1,3)))
        assertEquals(LayoutStatus.READY,o.layout(Motion.UNKNOWN,false,false).status)
        assertTrue(o.detach(1))
        assertFalse(o.update(grant(1,4)))
        assertFalse(o.attach(1))
        assertTrue(o.attach(2))
        assertFalse(o.update(grant(1,4)))
        assertEquals(LayoutStatus.NO_GRANT,o.layout(Motion.UNKNOWN,false,false).status)
        assertTrue(o.update(grant(2,1)))
    }
    @Test fun cacheInvalidatesOnEveryEvidenceOrPolicyChange() {
        val o=PortraitLayoutOwner()
        o.attach(1)
        o.update(grant(1,1))
        val a=o.layout(Motion.UNKNOWN,false,false)
        assertSame(a,o.layout(Motion.UNKNOWN,false,false))
        val b=o.layout(Motion.PARKED,true,false)
        assertNotSame(a,b)
        assertTrue(b.tiles.single { it.app==CarApp.YOUTUBE }.previewEligible)
        val c=o.layout(Motion.PARKED,false,false)
        assertFalse(c.tiles.single { it.app==CarApp.YOUTUBE }.previewEligible)
        val d=o.layout(Motion.PARKED,false,true)
        assertNotSame(c,d)
        assertTrue(o.update(grant(1,2,540,1080)))
        assertNotEquals(d.content,o.layout(Motion.PARKED,false,true).content)
        assertTrue(o.update(grant(1,3).copy(reservationsKnown=false)))
        assertEquals(LayoutStatus.NO_GRANT,o.layout(Motion.PARKED,false,true).status)
    }
    @Test fun invalidNewEvidenceNeverFallsBackAndCallerListIsCopied() {
        val o=PortraitLayoutOwner()
        o.attach(1)
        val g=grant(1,1)
        val mutable=g.reserved.toMutableList()
        o.update(g.copy(reserved=mutable))
        mutable.add(g.permitted)
        assertEquals(LayoutStatus.READY,o.layout(Motion.UNKNOWN,false,false).status)
        assertTrue(o.update(grant(1,2).copy(permitted=g.canvas)))
        assertEquals(LayoutStatus.INVALID,o.layout(Motion.UNKNOWN,false,false).status)
        assertFalse(o.update(g))
        assertTrue(o.layout(Motion.UNKNOWN,false,false).tiles.isEmpty())
    }
    @Test fun repeatedCacheHitsReuseKeyAndLayoutAndFontChangeInvalidates() {
        val o=PortraitLayoutOwner()
        o.attach(1); o.update(grant(1,1))
        val a=o.layout(Motion.UNKNOWN,false,false,100)
        val field=PortraitLayoutOwner::class.java.getDeclaredField("key").apply { isAccessible=true }
        val key=field.get(o)
        repeat(10000) {
            assertSame(a,o.layout(Motion.UNKNOWN,false,false,100))
            assertSame(key,field.get(o))
        }
        assertNotSame(a,o.layout(Motion.UNKNOWN,false,false,150))
        assertNotSame(key,field.get(o))
        o.setOem(true)
        assertNull(field.get(o))
        assertEquals(LayoutStatus.OEM_ACTIVE,o.layout(Motion.UNKNOWN,false,false,150).status)
    }
    @Test fun repeatedDetachReleasesGrantAndCacheAndRejectsOldEvidence() {
        val owner=PortraitLayoutOwner()
        val grantField=PortraitLayoutOwner::class.java.getDeclaredField("grant").apply { isAccessible=true }
        val cacheField=PortraitLayoutOwner::class.java.getDeclaredField("cached").apply { isAccessible=true }
        val state=DiagramRenderState()
        for(g in 1L..1000L) {
            assertTrue(owner.attach(g))
            assertEquals(LayoutStatus.NO_GRANT,owner.layout(Motion.UNKNOWN,false,false).status)
            val evidence=grant(g,1)
            assertTrue(owner.update(evidence))
            val ready=owner.layout(Motion.PARKED,true,false)
            assertEquals(LayoutStatus.READY,ready.status)
            assertTrue(state.update(ScreenFixture.SPLIT,ready,CarApp.MAPS))
            assertNotNull(state.previewFrame)
            assertTrue(owner.detach(g))
            assertNull(grantField.get(owner))
            assertNull(cacheField.get(owner))
            assertFalse(owner.matchesCurrentGrant(evidence))
            assertFalse(owner.update(evidence.copy(revision=2)))
            val empty=owner.layout(Motion.UNKNOWN,false,false)
            assertEquals(LayoutStatus.NO_GRANT,empty.status)
            assertTrue(state.update(ScreenFixture.SPLIT,empty,null))
            assertNull(state.previewFrame)
            assertTrue(state.layout.tiles.isEmpty())
            assertFalse(owner.attach(g))
        }
    }
}
