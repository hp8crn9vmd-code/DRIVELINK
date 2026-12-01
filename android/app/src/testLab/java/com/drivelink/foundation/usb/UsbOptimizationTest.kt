package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
class UsbOptimizationTest {
    private val a=Candidate(7,UsbMode.ACCESSORY)
    private fun open(c: UsbController,g: Long,now: Long) {
        assertEquals(PermissionStatus.GRANTED,c.authorize(g,7,now,true,true).status)
        assertEquals(UsbResult.ACCEPTED,c.open(g,7,true,true,true))
    }
    @Test fun integratedBudget() {
        val c=UsbController(8); c.scan(1,listOf(a),0)
        var now=0L
        for(g in 1L..3L) {
            open(c,g,now)
            c.offer(g,7,true,true,byteArrayOf(1))
            val t=c.transportFault(g,7,now,RetryCause.TRANSPORT)!!
            assertEquals(0,c.queued)
            assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(t,t.due-1,a,true,true))
            now=t.due
            assertEquals(UsbResult.ACCEPTED,c.retryConnection(t,now,a,true,true))
            assertEquals(UsbPhase.DISCOVERED,c.snapshot.phase)
            assertEquals(UsbResult.STALE,c.retryConnection(t,now,a,true,true))
        }
        open(c,4,now)
        assertNull(c.transportFault(4,7,now,RetryCause.TRANSPORT))
    }
    @Test fun revokedStops() {
        val c=UsbController(); c.scan(1,listOf(a),0); open(c,1,0)
        val t=c.transportFault(1,7,0,RetryCause.TIMEOUT)!!
        assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(t,250,a,true,false))
        assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(t,250,a,true,true))
    }
    @Test fun detachCancels() {
        val c=UsbController(); c.scan(1,listOf(a),0); open(c,1,0)
        val t=c.transportFault(1,7,0,RetryCause.TIMEOUT)!!
        c.scan(2,emptyList(),1)
        assertEquals(UsbResult.STALE,c.retryConnection(t,250,a,true,true))
    }
    @Test fun throughputFixture() {
        val q=UsbTransport(); q.start(1)
        val src=ByteArray(4096){it.toByte()}; val dst=ByteArray(4096)
        val start=System.nanoTime()
        repeat(10000) {
            assertEquals(4096,q.offer(1,src,0,src.size).count)
            assertEquals(4096,q.drain(1,dst,0,dst.size).count)
            assertArrayEquals(src,dst)
        }
        println("LAB FIFO bytes=40960000 elapsed_ns="+(System.nanoTime()-start))
        assertEquals(0,q.queued)
    }
    @Test fun staleScanCannotAdvanceClock() {
        val c=UsbController(); c.scan(2,listOf(a),0); open(c,1,0)
        assertEquals(DiscoveryResult.STALE,c.scan(1,listOf(a),10000))
        assertEquals(250L,c.transportFault(1,7,0,RetryCause.TIMEOUT)!!.due)
    }
    @Test fun terminalFaultWithRegressedClockCancelsRetry() {
        val c=UsbController(); c.scan(1,listOf(a),10); open(c,1,10)
        val t=c.transportFault(1,7,11,RetryCause.TIMEOUT)!!
        assertNull(c.transportFault(1,7,0,RetryCause.REVOKED))
        assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(t,t.due,a,true,true))
    }
    @Test fun terminalFaultClearsOpenBufferDespiteClock() {
        val c=UsbController(); c.scan(1,listOf(a),10); open(c,1,10)
        c.offer(1,7,true,true,byteArrayOf(1))
        assertNull(c.transportFault(1,7,0,RetryCause.REVOKED))
        assertEquals(0,c.queued)
        assertEquals(UsbPhase.FAULT,c.snapshot.phase)
    }
    @Test fun revokedRetryWithRegressedClockCancels() {
        val c=UsbController(); c.scan(1,listOf(a),10); open(c,1,10)
        val t=c.transportFault(1,7,11,RetryCause.TIMEOUT)!!
        assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(t,0,a,false,true))
        assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(t,t.due,a,true,true))
    }
}
