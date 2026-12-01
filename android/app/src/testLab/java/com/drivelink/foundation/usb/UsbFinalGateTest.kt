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
    @Test fun invalidTimeDetachClearsOpenSession() {
        val c=UsbController()
        c.scan(1,listOf(a),10)
        c.authorize(1,7,10,true,true)
        c.open(1,7,true,true,true)
        c.offer(1,7,true,true,byteArrayOf(1))
        assertEquals(DiscoveryResult.INVALID,c.scan(2,emptyList(),0))
        assertEquals(UsbPhase.IDLE,c.snapshot.phase)
        assertEquals(0,c.queued)
        assertEquals(TransferStatus.STALE,c.offer(1,7,true,true,byteArrayOf(2)).status)
        assertEquals(DiscoveryResult.STALE,c.scan(2,listOf(a),11))
        assertEquals(DiscoveryResult.SELECTED,c.scan(3,listOf(a),11))
        assertEquals(2L,c.snapshot.generation)
    }
    @Test fun staleInvalidTimeCannotClearCurrentSession() {
        val c=UsbController()
        c.scan(2,listOf(a),10)
        c.authorize(1,7,10,true,true)
        c.open(1,7,true,true,true)
        c.offer(1,7,true,true,byteArrayOf(1))
        assertEquals(DiscoveryResult.STALE,c.scan(1,emptyList(),0))
        assertEquals(UsbPhase.OPEN,c.snapshot.phase)
        assertEquals(1,c.queued)
    }
    @Test fun invalidTimeCancelsPendingRetry() {
        val c=UsbController()
        c.scan(1,listOf(a),10)
        c.authorize(1,7,10,true,true)
        c.open(1,7,true,true,true)
        val t=c.transportFault(1,7,10,RetryCause.TIMEOUT)!!
        assertEquals(DiscoveryResult.INVALID,c.scan(2,listOf(a),0))
        assertEquals(UsbResult.STALE,c.retryConnection(t,t.due,a,true,true))
        assertEquals(UsbPhase.IDLE,c.snapshot.phase)
    }
}
