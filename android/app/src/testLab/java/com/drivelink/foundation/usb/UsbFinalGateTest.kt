package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
class UsbFinalGateTest {
    private val a=Candidate(7,UsbMode.ACCESSORY)
    @Test fun staleScanDoesNotAdvanceClock() {
        val c=UsbController()
        c.scan(1,listOf(a),1)
        assertEquals(DiscoveryResult.STALE,c.scan(1,emptyList(),9999))
        assertEquals(DiscoveryResult.EMPTY,c.scan(2,emptyList(),2))
    }
    @Test fun sequenceExhaustionClears() {
        val c=UsbController()
        c.scan(1,listOf(a),1)
        c.authorize(1,7,1,true,true)
        c.open(1,7,true,true,true)
        c.offer(1,7,true,true,byteArrayOf(1))
        assertEquals(DiscoveryResult.EXHAUSTED,c.scan(Long.MAX_VALUE,listOf(a),2))
        assertEquals(UsbPhase.IDLE,c.snapshot.phase)
        assertEquals(0,c.queued)
    }
    @Test fun terminalFaultCancelsRetry() {
        val c=UsbController()
        c.scan(1,listOf(a),0)
        c.authorize(1,7,0,true,true)
        c.open(1,7,true,true,true)
        val t=c.transportFault(1,7,0,RetryCause.TRANSPORT)!!
        assertNull(c.transportFault(1,7,1,RetryCause.REVOKED))
        assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(t,250,a,true,true))
    }
}
