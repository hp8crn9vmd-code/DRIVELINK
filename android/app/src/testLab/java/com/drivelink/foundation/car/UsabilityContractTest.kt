package com.drivelink.foundation.car

import com.drivelink.foundation.design.VisualIdentity as V
import java.util.Locale
import org.junit.Assert.*
import org.junit.Test

class UsabilityContractTest {
    @Test fun actualPalettePairsMeetLabContrastThresholds() {
        for(p in listOf(V.light,V.dark)) {
            for(bg in listOf(p.background,p.surface)) {
                for(fg in listOf(p.text,p.accent,p.warning))
                    assertTrue("text contrast",V.contrast(fg,bg)>=4.5)
                assertTrue("outline contrast",V.contrast(p.outline,bg)>=3.0)
            }
            assertTrue(V.contrast(p.onAccent,p.accent)>=4.5)
            assertTrue(V.contrast(UsabilityContract.blockedInk(p),p.error)>=4.5)
        }
        assertTrue(V.minTouchDp>=48)
        assertTrue(V.roadTouchDp>=64)
    }

    @Test fun statesAndTileTextAreExplicitInArabicAndEnglish() {
        for(locale in listOf(Locale.US,Locale.forLanguageTag("ar-JO"))) {
            val labels=LayoutStatus.values().map { UsabilityContract.status(it,locale) }
            assertEquals(LayoutStatus.values().size,labels.toSet().size)
            assertTrue(labels.all { it.isNotBlank() })
            for(app in CarApp.values()) {
                val t=Tile(app,Area(0,0,64,64),false)
                val blocked=UsabilityContract.tileText(t,locale)
                val allowed=UsabilityContract.tileText(t.copy(previewEligible=true),locale)
                assertNotEquals(blocked,allowed)
                assertTrue(blocked.contains(CarInterface.label(app,locale)))
                assertTrue(allowed.contains(CarInterface.label(app,locale)))
            }
        }
    }

    @Test fun policyMatrixNeverEnablesRealOperations() {
        for(f in ScreenFixture.values()) for(m in Motion.values())
            for(fresh in listOf(false,true)) for(rtl in listOf(false,true))
                for(oem in listOf(false,true)) {
                    val v=CarInterface.layout(1,1,f.evidence(),oem,m,fresh,rtl)
                    assertFalse(v.realAppLaunch || v.realProjection)
                    if(oem) {
                        assertEquals(LayoutStatus.OEM_ACTIVE,v.status)
                        assertTrue(v.tiles.isEmpty())
                    } else {
                        assertEquals(LayoutStatus.READY,v.status)
                        assertEquals(m==Motion.PARKED && fresh,
                            v.tiles.single { it.app==CarApp.YOUTUBE }.previewEligible)
                    }
                }
    }

    @Test fun ambiguityCannotResolveToEligibleTile() {
        val a=Area(0,0,64,64)
        val v=CarLayout(LayoutStatus.READY,tiles=listOf(
            Tile(CarApp.MAPS,a,true),Tile(CarApp.YOUTUBE,a,false)))
        assertNull(AdaptiveViewport.previewHit(v,0,0))
        assertNull(AdaptiveViewport.previewHit(v.copy(status=LayoutStatus.STALE),0,0))
    }

    @Test fun observedOemRevisionCannotBeReplayed() {
        val o=PortraitLayoutOwner()
        val g=ScreenFixture.SPLIT.evidence()
        assertTrue(o.attach(1))
        assertTrue(o.update(g))
        assertTrue(o.setOem(true))
        assertFalse(o.update(g.copy(revision=5)))
        assertFalse(o.update(g.copy(revision=3)))
        assertTrue(o.setOem(false))
        assertFalse(o.update(g.copy(revision=5)))
        assertEquals(LayoutStatus.NO_GRANT,o.layout(Motion.PARKED,true,false).status)
        assertTrue(o.update(g.copy(revision=6)))
        assertEquals(LayoutStatus.READY,o.layout(Motion.UNKNOWN,false,false).status)
    }
}
