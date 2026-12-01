package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
class UsbControllerTest {
    private val a=Candidate(7,UsbMode.ACCESSORY)
    private fun ready(c: UsbController,seq: Long,g: Long) {
        assertEquals(DiscoveryResult.SELECTED,c.scan(seq,listOf(a)))
        assertEquals(PermissionStatus.GRANTED,c.authorize(g,7,seq,true,true).status)
        assertEquals(UsbResult.ACCEPTED,c.open(g,7,true,true,true))
    }
    @Test fun lifecycle() {
        val c=UsbController(8); ready(c,1,1)
        assertEquals(TransferStatus.OK,c.offer(1,7,true,true,byteArrayOf(1,2)).status)
        val out=ByteArray(2); c.drain(1,7,true,true,out)
        assertArrayEquals(byteArrayOf(1,2),out)
        c.scan(2,emptyList()); assertEquals(UsbPhase.IDLE,c.snapshot.phase)
    }
    @Test fun noPermission() {
        val c=UsbController(); c.scan(1,listOf(a))
        assertEquals(UsbResult.UNAVAILABLE,c.open(1,7,true,true,true))
    }
    @Test fun revocation() {
        val c=UsbController(); ready(c,1,1)
        c.offer(1,7,true,true,byteArrayOf(1))
        assertEquals(TransferStatus.CLOSED,c.drain(1,7,true,false,ByteArray(1)).status)
        assertEquals(0,c.queued); assertEquals(UsbPhase.FAULT,c.snapshot.phase)
    }
    @Test fun replacement() {
        val c=UsbController(); ready(c,1,1)
        c.offer(1,7,true,true,byteArrayOf(1))
        c.scan(2,listOf(Candidate(8,UsbMode.ACCESSORY)))
        assertEquals(0,c.queued)
        assertEquals(TransferStatus.STALE,c.offer(1,7,true,true,byteArrayOf(1)).status)
    }
    @Test fun staleCallback() {
        val c=UsbController(); c.scan(1,listOf(a))
        val t=c.authorize(1,7,1,true,false).ticket!!
        c.scan(2,emptyList()); c.scan(3,listOf(a))
        assertEquals(PermissionStatus.STALE,c.complete(t,4,true,true))
    }
    @Test fun ambiguity() {
        val c=UsbController(); ready(c,1,1)
        c.offer(1,7,true,true,byteArrayOf(1))
        c.scan(2,listOf(a,Candidate(8,UsbMode.ACCESSORY)))
        assertEquals(0,c.queued); assertEquals(UsbPhase.IDLE,c.snapshot.phase)
    }
    @Test fun grantLostBeforeOpen() {
        val c=UsbController(); c.scan(1,listOf(a)); c.authorize(1,7,1,true,true)
        assertEquals(UsbResult.UNAVAILABLE,c.open(1,7,true,false,true))
        assertEquals(UsbPhase.FAULT,c.snapshot.phase)
    }
    @Test fun cycles() {
        val c=UsbController(8)
        for(g in 1L..1000L) {
            ready(c,2*g-1,g)
            c.offer(g,7,true,true,byteArrayOf(1))
            c.scan(2*g,emptyList())
            assertEquals(0,c.queued)
        }
    }
    @Test fun exhaustionClearsOpenBuffer() {
        val c=UsbController(8); ready(c,1,1)
        c.offer(1,7,true,true,byteArrayOf(1))
        assertEquals(DiscoveryResult.EXHAUSTED,c.scan(Long.MAX_VALUE,listOf(a)))
        assertEquals(0,c.queued)
        assertEquals(UsbPhase.IDLE,c.snapshot.phase)
        assertEquals(TransferStatus.STALE,c.offer(1,7,true,true,byteArrayOf(2)).status)
    }
    @Test fun withdrawnConsentFaultsPendingSession() {
        val c=UsbController(); c.scan(1,listOf(a))
        val t=c.authorize(1,7,1,true,false).ticket!!
        assertEquals(PermissionStatus.BLOCKED,c.authorize(1,7,2,false,false).status)
        assertEquals(UsbPhase.FAULT,c.snapshot.phase)
        assertEquals(PermissionStatus.STALE,c.complete(t,3,true,true))
        assertEquals(UsbResult.UNAVAILABLE,c.open(1,7,true,true,true))
    }
}
