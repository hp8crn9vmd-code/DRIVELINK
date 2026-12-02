package com.drivelink.foundation.car

import java.util.Locale
import org.junit.Assert.*
import org.junit.Test

class CarInterfaceTest {
    @Test fun fiveShapesAndDirectionsStayWithinGrant() {
        for(f in ScreenFixture.values()) for(rtl in listOf(false,true)) {
            val v=CarInterface.layout(1,1,f.evidence(),false,Motion.UNKNOWN,false,rtl)
            assertEquals(LayoutStatus.READY,v.status)
            assertEquals(CarApp.values().toList(),v.tiles.map { it.app })
            val content=requireNotNull(v.content)
            assertTrue(f.grant.contains(content))
            for(t in v.tiles) {
                assertTrue(f.grant.contains(t.bounds))
                assertTrue(t.bounds.w>=64 && t.bounds.h>=64)
                assertFalse(t.bounds.overlaps(content))
                assertFalse(f.reserved.any { it.overlaps(t.bounds) })
            }
            assertFalse(v.realAppLaunch || v.realProjection)
            for(i in v.tiles.indices) for(j in i+1 until v.tiles.size)
                assertFalse(v.tiles[i].bounds.overlaps(v.tiles[j].bounds))
            if(v.rail==Rail.START) {
                assertTrue(v.tiles[0].bounds.y<v.tiles[1].bounds.y)
                if(rtl) assertTrue(v.tiles[0].bounds.x>content.x)
                else assertTrue(v.tiles[0].bounds.x<content.x)
            } else if(rtl) assertTrue(v.tiles[0].bounds.x>v.tiles[1].bounds.x)
            else assertTrue(v.tiles[0].bounds.x<v.tiles[1].bounds.x)
        }
    }
    @Test fun videoRequiresFreshParkedEvidence() {
        for(m in Motion.values()) for(fresh in listOf(false,true)) {
            val v=CarInterface.layout(1,1,ScreenFixture.PORTRAIT.evidence(),false,m,fresh,false)
            assertEquals(m==Motion.PARKED && fresh,v.tiles.single { it.app==CarApp.YOUTUBE }.previewEligible)
            assertFalse(v.realAppLaunch || v.realProjection)
        }
    }
    @Test fun oemAndMissingOrStaleEvidenceRemoveAllTiles() {
        val g=ScreenFixture.SPLIT.evidence()
        val results=listOf(
            CarInterface.layout(1,1,g,true,Motion.PARKED,true,false) to LayoutStatus.OEM_ACTIVE,
            CarInterface.layout(1,1,null,false,Motion.PARKED,true,false) to LayoutStatus.NO_GRANT,
            CarInterface.layout(1,1,g.copy(reservationsKnown=false),false,Motion.PARKED,true,false) to LayoutStatus.NO_GRANT,
            CarInterface.layout(2,1,g,false,Motion.PARKED,true,false) to LayoutStatus.STALE,
            CarInterface.layout(1,2,g,false,Motion.PARKED,true,false) to LayoutStatus.STALE)
        for((v,status) in results) {
            assertEquals(status,v.status)
            assertTrue(v.tiles.isEmpty())
            assertNull(v.content)
        }
    }
    @Test fun malformedOrSmallGrantsFailClosed() {
        val g=ScreenFixture.SPLIT.evidence()
        val cases=listOf(g.copy(permitted=g.canvas) to LayoutStatus.INVALID,
            g.copy(permitted=Area(0,150,40,40)) to LayoutStatus.TOO_SMALL,
            g.copy(permitted=Area(Int.MAX_VALUE,0,100,100)) to LayoutStatus.INVALID,
            g.copy(reserved=listOf(Area(0,0,0,10))) to LayoutStatus.INVALID)
        for((grant,status) in cases) {
            val v=CarInterface.layout(1,1,grant,false,Motion.UNKNOWN,false,false)
            assertEquals(status,v.status)
            assertTrue(v.tiles.isEmpty())
        }
    }
    @Test fun labelsAreDistinctInBothLanguages() {
        for(locale in listOf(Locale.US,Locale.forLanguageTag("ar-JO"))) {
            assertEquals(5,CarApp.values().map { CarInterface.label(it,locale) }.toSet().size)
        }
    }
}
