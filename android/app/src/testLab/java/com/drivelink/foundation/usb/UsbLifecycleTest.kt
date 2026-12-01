package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
class UsbLifecycleTest {
    @Test fun happyPath() {
        val u = UsbLifecycle()
        assertEquals(UsbResult.ACCEPTED,u.discover(1,1))
        assertEquals(UsbResult.ACCEPTED,u.permission(1,true))
        assertEquals(UsbResult.ACCEPTED,u.opened(1,true))
        assertEquals(UsbPhase.OPEN,u.snapshot.phase)
        assertEquals(UsbResult.ACCEPTED,u.detach(1))
        assertEquals(UsbPhase.IDLE,u.snapshot.phase)
    }
    @Test fun ambiguous() {
        val u = UsbLifecycle()
        assertEquals(UsbResult.UNAVAILABLE,u.discover(1,2))
        assertEquals(UsbResult.UNAVAILABLE,u.permission(1,true))
    }
    @Test fun denied() {
        val u = UsbLifecycle()
        u.discover(1,1)
        u.permission(1,false)
        assertEquals(UsbPhase.FAULT,u.snapshot.phase)
        assertEquals(UsbResult.UNAVAILABLE,u.opened(1,true))
    }
    @Test fun stale() {
        val u = UsbLifecycle()
        u.discover(1,1); u.detach(1); u.discover(2,1)
        assertEquals(UsbResult.STALE,u.permission(1,true))
        assertEquals(UsbResult.STALE,u.detach(1))
        assertEquals(UsbPhase.DISCOVERED,u.snapshot.phase)
    }
    @Test fun invalidOrder() {
        val u = UsbLifecycle()
        u.discover(1,1)
        assertEquals(UsbResult.UNAVAILABLE,u.opened(1,true))
        assertEquals(UsbResult.UNAVAILABLE,u.discover(2,1))
    }
    @Test fun failedOpen() {
        val u = UsbLifecycle()
        u.discover(1,1); u.permission(1,true); u.opened(1,false)
        assertEquals(UsbPhase.FAULT,u.snapshot.phase)
    }
    @Test fun cycles() {
        val u = UsbLifecycle()
        for (g in 1L..1000L) {
            assertEquals(UsbResult.ACCEPTED,u.discover(g,1))
            u.permission(g,true); u.opened(g,true)
            assertEquals(UsbPhase.OPEN,u.snapshot.phase)
            u.detach(g)
        }
    }
    @Test fun invalidCountDoesNotConsumeGeneration() {
        val u = UsbLifecycle()
        assertEquals(UsbResult.INVALID,u.discover(1,-1))
        assertEquals(UsbSnapshot(),u.snapshot)
        assertEquals(UsbResult.ACCEPTED,u.discover(1,1))
    }
    @Test fun ambiguousGenerationCannotBeReused() {
        val u = UsbLifecycle()
        assertEquals(UsbResult.UNAVAILABLE,u.discover(1,2))
        assertEquals(UsbResult.STALE,u.discover(1,1))
        assertEquals(UsbResult.UNAVAILABLE,u.permission(1,true))
        assertEquals(UsbResult.ACCEPTED,u.discover(2,1))
    }
    @Test fun lateCallbacksAfterDetachCannotReopen() {
        val u = UsbLifecycle()
        u.discover(1,1); u.permission(1,true); u.detach(1)
        assertEquals(UsbResult.UNAVAILABLE,u.opened(1,true))
        assertEquals(UsbResult.UNAVAILABLE,u.permission(1,true))
        assertEquals(UsbPhase.IDLE,u.snapshot.phase)
        assertEquals(UsbResult.ACCEPTED,u.discover(2,1))
        assertEquals(UsbResult.STALE,u.opened(1,true))
        assertEquals(UsbPhase.DISCOVERED,u.snapshot.phase)
    }
    @Test fun generationExhaustionFailsClosed() {
        val u = UsbLifecycle()
        assertEquals(UsbResult.ACCEPTED,u.discover(Long.MAX_VALUE,1))
        assertEquals(UsbResult.ACCEPTED,u.detach(Long.MAX_VALUE))
        for (g in listOf(Long.MIN_VALUE,0L,1L,Long.MAX_VALUE)) {
            assertEquals(UsbResult.STALE,u.discover(g,1))
        }
        assertEquals(UsbPhase.IDLE,u.snapshot.phase)
    }
}
