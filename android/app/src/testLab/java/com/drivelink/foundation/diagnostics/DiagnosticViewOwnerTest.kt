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
    @Test fun explicitRefusalReleasesControllerAndRequiresNewConsent() {
        val created = mutableListOf<UsbController>()
        val view = DiagnosticViewOwner { journal ->
            UsbController(journal = journal).also { created.add(it) }
        }
        view.expose(true)
        assertTrue(view.enable(true))
        assertTrue(view.scan())
        val old = created.single()
        assertTrue(view.summary().contains("USB_SELECTED"))
        assertFalse(view.enable(false))
        assertTrue(view.active)
        assertFalse(view.recording)
        assertTrue(old.closed)
        assertEquals(UsbPhase.IDLE, old.snapshot.phase)
        assertEquals(0, old.retainedPayloadBytes)
        assertTrue(view.summary().contains("DISABLED"))
        assertFalse(view.scan())
        assertFalse(view.enable(false))
        assertTrue(view.enable(true))
        assertFalse(view.summary().contains("USB_"))
        assertTrue(view.scan())
        assertEquals(2, created.size)
        assertNotSame(old, created.last())
        view.expose(false)
        assertTrue(created.all { it.closed })
    }

    @Test fun allExposurePredicatesRequiredAndAnyLossRetiresRecording() {
        val created=mutableListOf<UsbController>()
        val view=DiagnosticViewOwner { journal ->
            UsbController(journal=journal).also { created.add(it) }
        }
        repeat(20) {
            for (mask in 0..14) {
                view.syncExposure(true,true,true,true)
                assertTrue(view.enable(true))
                assertTrue(view.scan())
                val old=created.last()
                assertTrue(view.recording)
                assertTrue(view.summary().contains("USB_SELECTED"))
                view.syncExposure(mask and 1 != 0,mask and 2 != 0,
                    mask and 4 != 0,mask and 8 != 0)
                assertFalse(view.active)
                assertFalse(view.recording)
                assertTrue(old.closed)
                assertFalse(view.summary().contains("USB_SELECTED"))
                assertFalse(view.scan())
                assertFalse(view.enable(true))
                view.syncExposure(true,true,true,true)
                assertTrue(view.active)
                assertFalse(view.recording)
                assertFalse(view.scan())
            }
        }
        assertEquals(300,created.size)
        assertTrue(created.all { it.closed })
        view.expose(false)
    }
}
