package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
class UsbDiscoveryTest {
    private val a = Candidate(1,UsbMode.ACCESSORY)
    private val b = Candidate(2,UsbMode.ACCESSORY)
    @Test fun selectAndDuplicate() {
        val d=UsbDiscovery()
        assertEquals(DiscoveryResult.SELECTED,d.scan(1,listOf(a)))
        assertEquals(DiscoveryResult.DUPLICATE,d.scan(2,listOf(a)))
        assertEquals(1L,d.snapshot.generation)
    }
    @Test fun detachAndReattach() {
        val d=UsbDiscovery()
        d.scan(1,listOf(a))
        assertEquals(DiscoveryResult.EMPTY,d.scan(2,emptyList()))
        assertEquals(UsbPhase.IDLE,d.snapshot.phase)
        d.scan(3,listOf(a))
        assertEquals(2L,d.snapshot.generation)
    }
    @Test fun ambiguousRevokes() {
        val d=UsbDiscovery()
        d.scan(1,listOf(a))
        assertEquals(DiscoveryResult.AMBIGUOUS,d.scan(2,listOf(a,b)))
        assertNull(d.selected)
        assertEquals(UsbPhase.IDLE,d.snapshot.phase)
    }
    @Test fun replacement() {
        val d=UsbDiscovery()
        d.scan(1,listOf(a)); d.scan(2,listOf(b))
        assertEquals(b,d.selected)
        assertEquals(2L,d.snapshot.generation)
    }
    @Test fun stale() {
        val d=UsbDiscovery()
        d.scan(2,listOf(a))
        assertEquals(DiscoveryResult.STALE,d.scan(1,emptyList()))
        assertEquals(a,d.selected)
    }
    @Test fun unsupportedModes() {
        val d=UsbDiscovery()
        for ((i,m) in listOf(UsbMode.HOST,UsbMode.UNKNOWN).withIndex())
            assertEquals(DiscoveryResult.UNSUPPORTED,d.scan(i.toLong()+1,listOf(Candidate(1,m))))
        assertNull(d.selected)
    }
    @Test fun invalidRevokes() {
        val d=UsbDiscovery()
        d.scan(1,listOf(a))
        assertEquals(DiscoveryResult.INVALID,d.scan(2,listOf(a,a)))
        assertNull(d.selected)
        assertEquals(DiscoveryResult.INVALID,d.scan(3,listOf(Candidate(0,UsbMode.ACCESSORY))))
        assertEquals(DiscoveryResult.INVALID,d.scan(4,(1L..65L).map { Candidate(it,UsbMode.ACCESSORY) }))
    }
    @Test fun repeatedSnapshots() {
        val d=UsbDiscovery()
        d.scan(1,listOf(a))
        for (s in 2L..10001L) assertEquals(DiscoveryResult.DUPLICATE,d.scan(s,listOf(a)))
        assertEquals(1L,d.snapshot.generation)
    }
}
