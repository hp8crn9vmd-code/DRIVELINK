package com.drivelink.foundation.car

import org.junit.Assert.*
import org.junit.Test

class DiagramRenderStateTest {
    private fun layout(f:ScreenFixture,motion:Motion=Motion.UNKNOWN):CarLayout =
        CarInterface.layout(1,1,f.evidence(),false,motion,motion==Motion.PARKED,false)

    @Test fun identicalRequestsDoNotInvalidate() {
        val f=ScreenFixture.PORTRAIT
        val s=DiagramRenderState()
        val v=layout(f)
        assertEquals(LayoutStatus.READY,v.status)
        assertTrue(s.update(f,v,CarApp.MAPS))
        val frame=s.previewFrame
        assertNotNull(frame)
        repeat(10000) { assertFalse(s.update(f,v,CarApp.MAPS)) }
        assertSame(frame,s.previewFrame)
        assertFalse(s.update(f,v.copy(),CarApp.PHONE))
        assertSame(frame,s.previewFrame)
    }

    @Test fun geometryAndEligibilityChangesInvalidate() {
        val s=DiagramRenderState()
        val f=ScreenFixture.PORTRAIT
        assertTrue(s.update(f,layout(f),CarApp.MAPS))
        assertTrue(s.update(f,layout(f,Motion.PARKED),CarApp.MAPS))
        val next=ScreenFixture.LANDSCAPE
        assertTrue(s.update(next,layout(next),CarApp.MAPS))
        assertEquals(next,s.fixture)
        assertEquals(LandscapeLayout.fit(16,9,requireNotNull(s.layout.content)),s.previewFrame)
    }

    @Test fun previewRemovalAndOemTakeoverInvalidateImmediately() {
        val s=DiagramRenderState()
        val f=ScreenFixture.PORTRAIT
        val v=layout(f)
        assertTrue(s.update(f,v,CarApp.MAPS))
        assertTrue(s.update(f,v,null))
        assertNull(s.previewFrame)
        assertFalse(s.update(f,v,null))
        assertTrue(s.update(f,v,CarApp.MAPS))
        assertTrue(s.update(f,CarLayout(LayoutStatus.OEM_ACTIVE),CarApp.MAPS))
        assertNull(s.previewFrame)
        assertEquals(LayoutStatus.OEM_ACTIVE,s.layout.status)
        assertTrue(s.update(f,CarLayout(LayoutStatus.NO_GRANT),null))
        assertTrue(s.update(f,v,CarApp.MAPS))
        assertNotNull(s.previewFrame)
    }
}
