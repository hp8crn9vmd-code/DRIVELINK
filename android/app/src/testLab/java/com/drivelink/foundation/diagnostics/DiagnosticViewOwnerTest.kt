package com.drivelink.foundation.diagnostics

import com.drivelink.foundation.usb.UsbController
import com.drivelink.foundation.usb.UsbPhase
import org.junit.Assert.*
import org.junit.Test

class DiagnosticViewOwnerTest {
    @Test fun repeatedExposureLossRetiresExactOwnerAndRequiresFreshConsent() {
        val created = mutableListOf<UsbController>()
        val view = DiagnosticViewOwner { journal ->
            UsbController(journal = journal).also { created.add(it) }
        }
        assertFalse(view.scan())
        assertFalse(view.enable(true))
        repeat(1000) { index ->
            view.expose(true)
            assertFalse(view.recording)
            assertFalse(view.scan())
            assertFalse(view.enable(false))
            assertTrue(view.enable(true))
            assertTrue(view.scan())
            val current = created.last()
            assertEquals(index + 1, created.size)
            assertEquals(UsbPhase.DISCOVERED, current.snapshot.phase)
            assertTrue(view.summary().contains("USB_SELECTED"))
            view.expose(true)
            assertSame(current, created.last())
            assertTrue(view.recording)
            view.expose(false)
            view.expose(false)
            assertTrue(current.closed)
            assertEquals(UsbPhase.IDLE, current.snapshot.phase)
            assertEquals(0, current.retainedPayloadBytes)
            assertFalse(view.active)
            assertFalse(view.recording)
            assertTrue(view.summary().contains("DISABLED"))
            assertFalse(view.scan())
        }
        assertTrue(created.all { it.closed })
    }

    @Test fun clearRetainsConsentButDisableReleasesController() {
        val created = mutableListOf<UsbController>()
        val view = DiagnosticViewOwner { journal ->
            UsbController(journal = journal).also { created.add(it) }
        }
        view.expose(true)
        assertTrue(view.enable(true))
        assertTrue(view.scan())
        val old = created.single()
        view.clear()
        assertTrue(view.recording)
        assertFalse(old.closed)
        assertFalse(view.summary().contains("USB_SELECTED"))
        view.disable()
        assertTrue(view.active)
        assertFalse(view.recording)
        assertTrue(old.closed)
        assertFalse(view.scan())
        assertTrue(view.enable(true))
        assertFalse(view.summary().contains("USB_"))
        assertTrue(view.scan())
        assertEquals(2, created.size)
        assertNotSame(old, created.last())
        assertEquals(UsbPhase.DISCOVERED, created.last().snapshot.phase)
        view.expose(false)
        assertTrue(created.last().closed)
    }
}
