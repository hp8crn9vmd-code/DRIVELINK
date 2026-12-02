package com.drivelink.foundation.design

import java.util.Locale
import org.junit.Assert.*
import org.junit.Test

class VisualIdentityTest {
    @Test fun paletteTextContrast() {
        for (p in listOf(VisualIdentity.dark, VisualIdentity.light)) {
            for (surface in listOf(p.background, p.surface)) {
                for (text in listOf(p.text, p.muted, p.accent, p.success, p.warning, p.error)) {
                    assertTrue("text contrast", VisualIdentity.contrast(text, surface) >= 4.5)
                }
                assertTrue("outline contrast", VisualIdentity.contrast(p.outline, surface) >= 3.0)
            }
            assertTrue(VisualIdentity.contrast(p.onAccent, p.accent) >= 4.5)
        }
    }

    @Test fun contrastReferenceAndSymmetry() {
        assertEquals(21.0, VisualIdentity.contrast(0, 0xFFFFFF), 0.0001)
        assertEquals(1.0, VisualIdentity.contrast(0x123456, 0x123456), 0.0001)
        assertEquals(VisualIdentity.contrast(0x123456, 0xFEDCBA),
            VisualIdentity.contrast(0xFEDCBA, 0x123456), 0.0001)
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsInvalidRgb() { VisualIdentity.contrast(-1, 0) }

    @Test fun arabicAndEnglishLogicalEdges() {
        val ar = VisualIdentity.direction(Locale.forLanguageTag("ar-JO"))
        val en = VisualIdentity.direction(Locale.US)
        assertEquals(VisualIdentity.Direction.RTL, ar)
        assertEquals(VisualIdentity.Direction.LTR, en)
        assertEquals(VisualIdentity.PhysicalEdge.RIGHT, VisualIdentity.edge(VisualIdentity.LogicalEdge.START, ar))
        assertEquals(VisualIdentity.PhysicalEdge.LEFT, VisualIdentity.edge(VisualIdentity.LogicalEdge.END, ar))
        assertEquals(VisualIdentity.PhysicalEdge.LEFT, VisualIdentity.edge(VisualIdentity.LogicalEdge.START, en))
        assertEquals(VisualIdentity.PhysicalEdge.RIGHT, VisualIdentity.edge(VisualIdentity.LogicalEdge.END, en))
    }

    @Test fun onlyNavigationIconsMirror() {
        for (icon in VisualIdentity.Icon.values()) {
            assertFalse(VisualIdentity.mirror(icon, VisualIdentity.Direction.LTR))
            assertEquals(icon == VisualIdentity.Icon.BACK || icon == VisualIdentity.Icon.FORWARD,
                VisualIdentity.mirror(icon, VisualIdentity.Direction.RTL))
        }
    }

    @Test fun localizedStatusIsExplicitAndDistinct() {
        val ar = Locale.forLanguageTag("ar")
        val statuses = VisualIdentity.Status.values()
        assertEquals(statuses.size, statuses.map { VisualIdentity.statusLabel(it, ar) }.toSet().size)
        assertEquals(statuses.size, statuses.map { VisualIdentity.statusLabel(it, Locale.US) }.toSet().size)
        assertEquals("غير معروف", VisualIdentity.statusLabel(VisualIdentity.Status.UNKNOWN, ar))
        assertEquals("غير مدعوم", VisualIdentity.statusLabel(VisualIdentity.Status.UNSUPPORTED, ar))
        assertEquals("Unknown", VisualIdentity.statusLabel(VisualIdentity.Status.UNKNOWN, Locale.US))
    }

    @Test fun dimensionsAreBoundedAndOrdered() {
        assertEquals(48, VisualIdentity.minTouchDp)
        assertEquals(64, VisualIdentity.roadTouchDp)
        assertTrue(VisualIdentity.titleSp > VisualIdentity.bodySp)
        assertEquals(listOf(4, 8, 12, 16, 24, 32), VisualIdentity.spacingDp)
    }
}
