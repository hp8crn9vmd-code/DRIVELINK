package com.drivelink.foundation.car

import org.junit.Assert.*
import org.junit.Test

class LandscapeLayoutTest {
    @Test fun ratiosChooseRailWithoutCrossingGrant() {
        for(f in listOf(ScreenFixture.LANDSCAPE_4_3,ScreenFixture.LANDSCAPE_16_9,
            ScreenFixture.LANDSCAPE_16_10,ScreenFixture.LANDSCAPE_21_9,ScreenFixture.LANDSCAPE_32_9))
            for(rtl in listOf(false,true)) {
                val v=CarInterface.layout(1,1,f.evidence(),false,Motion.UNKNOWN,false,rtl)
                assertEquals(LayoutStatus.READY,v.status)
                assertEquals(if(f.canvas.h>=368) Rail.START else Rail.BOTTOM,v.rail)
                assertTrue(f.grant.contains(requireNotNull(v.content)))
                assertEquals(5,v.tiles.size)
                assertTrue(v.tiles.all { f.grant.contains(it.bounds) && it.bounds.w>=64 && it.bounds.h>=64 })
                assertFalse(v.tiles.single { it.app==CarApp.YOUTUBE }.previewEligible)
            }
    }
    @Test fun fitUsesOneScaleWithinIntegerRounding() {
        for((w,h) in listOf(16 to 9,9 to 16,4 to 3,32 to 9,1 to 1))
            for(box in listOf(Area(8,8,640,360),Area(10,20,320,700),Area(50,60,900,240))) {
                val r=requireNotNull(LandscapeLayout.fit(w,h,box))
                assertTrue(box.contains(r))
                assertTrue(r.w==box.w || r.h==box.h)
                assertTrue(kotlin.math.abs(r.w.toLong()*h-r.h.toLong()*w)<maxOf(w,h))
                assertTrue(kotlin.math.abs((r.x-box.x)*2+r.w-box.w)<=1)
                assertTrue(kotlin.math.abs((r.y-box.y)*2+r.h-box.h)<=1)
            }
        assertNull(LandscapeLayout.fit(0,1,Area(0,0,100,100)))
        assertNull(LandscapeLayout.fit(8192,1,Area(0,0,1,1)))
    }
    @Test fun preferenceSurvivesOrientationButNeverRestoresPrivilege() {
        val owner=PortraitLayoutOwner()
        owner.attach(1)
        owner.update(ScreenFixture.PORTRAIT.evidence())
        val chosen=PreviewSelection(CarApp.YOUTUBE)
        assertEquals(CarApp.YOUTUBE,chosen.visible(owner.layout(Motion.PARKED,true,false)))
        owner.update(ScreenFixture.LANDSCAPE_16_9.evidence().copy(revision=2))
        assertNull(chosen.visible(owner.layout(Motion.UNKNOWN,false,false)))
        assertEquals(CarApp.YOUTUBE,chosen.preferred)
        assertEquals(CarApp.MAPS,PreviewSelection().visible(owner.layout(Motion.UNKNOWN,false,false)))
        owner.setOem(true)
        assertNull(chosen.visible(owner.layout(Motion.PARKED,true,false)))
        owner.setOem(false)
        assertNull(chosen.visible(owner.layout(Motion.PARKED,true,false)))
    }
    @Test fun narrowGrantedAreaUsesItsOwnShapeNotCanvas() {
        val g=Grant(1,1,Area(0,0,900,480),Area(300,0,300,480),
            listOf(Area(0,0,300,480),Area(600,0,300,480)),true)
        val v=CarInterface.layout(1,1,g,false,Motion.UNKNOWN,false,true)
        assertEquals(LayoutStatus.READY,v.status)
        assertEquals(Rail.BOTTOM,v.rail)
        assertTrue(v.tiles.all { g.permitted.contains(it.bounds) })
    }
}
