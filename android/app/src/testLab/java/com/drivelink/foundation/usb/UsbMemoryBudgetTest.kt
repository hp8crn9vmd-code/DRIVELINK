package com.drivelink.foundation.usb

import org.junit.Assert.*
import org.junit.Test

class UsbMemoryBudgetTest {
    @Test fun idleAndEmptyOpenDoNotAllocate() {
        val q=UsbTransport()
        assertEquals(0,q.retainedPayloadBytes)
        assertEquals(TransferStatus.OK,q.start(1))
        assertEquals(0,q.retainedPayloadBytes)
        val dst=ByteArray(4)
        assertEquals(TransferStatus.EMPTY,q.drain(1,dst,0,4).status)
        assertEquals(Transfer(TransferStatus.OK),q.offer(1,dst,4,0))
        assertEquals(0,q.retainedPayloadBytes)
        assertEquals(TransferStatus.OK,q.close(1))
        assertEquals(0,q.retainedPayloadBytes)
    }
    @Test fun rejectedOffersNeverAllocate() {
        val q=UsbTransport(4)
        val bytes=ByteArray(5)
        assertEquals(TransferStatus.STALE,q.offer(1,bytes,0,1).status)
        q.start(1)
        assertEquals(TransferStatus.FULL,q.offer(1,bytes,0,5).status)
        assertEquals(TransferStatus.INVALID,q.offer(1,bytes,1,Int.MAX_VALUE).status)
        assertEquals(TransferStatus.STALE,q.offer(2,bytes,0,1).status)
        assertEquals(0,q.retainedPayloadBytes)
        assertEquals(0,q.queued)
    }
    @Test fun retainsOneAdaptivePayloadUntilClose() {
        val q=UsbTransport(65536)
        q.start(1)
        val src=ByteArray(4096){it.toByte()}
        val dst=ByteArray(4096)
        repeat(10000) {
            assertEquals(Transfer(TransferStatus.OK,4096),q.offer(1,src,0,src.size))
            assertEquals(4096,q.retainedPayloadBytes)
            assertEquals(Transfer(TransferStatus.OK,4096),q.drain(1,dst,0,dst.size))
            assertArrayEquals(src,dst)
            assertEquals(4096,q.retainedPayloadBytes)
            assertEquals(0,q.queued)
        }
        assertEquals(TransferStatus.OK,q.close(1))
        assertEquals(0,q.retainedPayloadBytes)
    }
    @Test fun repeatedGenerationsDiscardOldPayload() {
        val q=UsbTransport(31)
        val src=ByteArray(31){0x5a}
        val dst=ByteArray(31)
        repeat(1000) { i ->
            val g=i+1L
            assertEquals(TransferStatus.OK,q.start(g))
            assertEquals(0,q.retainedPayloadBytes)
            assertEquals(TransferStatus.EMPTY,q.drain(g,dst,0,dst.size).status)
            assertEquals(TransferStatus.OK,q.offer(g,src,0,src.size).status)
            assertEquals(31,q.retainedPayloadBytes)
            assertEquals(TransferStatus.OK,q.close(g))
            assertEquals(0,q.queued)
            assertEquals(0,q.retainedPayloadBytes)
            assertEquals(TransferStatus.CLOSED,q.drain(g,dst,0,dst.size).status)
        }
    }
    @Test fun maxCapacityIsLazyAndBounded() {
        val q=UsbTransport(1048576)
        q.start(1)
        assertEquals(0,q.retainedPayloadBytes)
        val bytes=ByteArray(1048576)
        assertEquals(TransferStatus.OK,q.offer(1,bytes,0,bytes.size).status)
        assertEquals(1048576,q.retainedPayloadBytes)
        assertEquals(TransferStatus.FULL,q.offer(1,bytes,0,1).status)
        q.close(1)
        assertEquals(0,q.retainedPayloadBytes)
    }
    @Test fun controllerDetachesAndRevokesReleasePayload() {
        val c=UsbController(64)
        val a=Candidate(7,UsbMode.ACCESSORY)
        assertEquals(0,c.retainedPayloadBytes)
        c.scan(1,listOf(a),1)
        assertEquals(PermissionStatus.GRANTED,c.authorize(1,7,1,true,true).status)
        assertEquals(UsbResult.ACCEPTED,c.open(1,7,true,true,true))
        assertEquals(0,c.retainedPayloadBytes)
        c.offer(1,7,true,true,byteArrayOf(42))
        assertEquals(64,c.retainedPayloadBytes)
        c.scan(2,emptyList(),2)
        assertEquals(0,c.retainedPayloadBytes)
        c.scan(3,listOf(a),3)
        assertEquals(PermissionStatus.GRANTED,c.authorize(2,7,3,true,true).status)
        assertEquals(UsbResult.ACCEPTED,c.open(2,7,true,true,true))
        c.offer(2,7,true,true,byteArrayOf(42))
        assertEquals(64,c.retainedPayloadBytes)
        assertEquals(TransferStatus.CLOSED,c.drain(2,7,true,false,ByteArray(1)).status)
        assertEquals(0,c.retainedPayloadBytes)
        assertEquals(0,c.queued)
    }
    @Test fun wrappedGrowthPreservesFifoAndWipesReplacedArray() {
        val q=UsbTransport(16384)
        q.start(1)
        val a=ByteArray(3500){(it%251).toByte()}
        val b=ByteArray(3000){(it%127).toByte()}
        val c=ByteArray(2000){(it%97).toByte()}
        assertEquals(TransferStatus.OK,q.offer(1,a,0,a.size).status)
        assertEquals(3500,q.retainedPayloadBytes)
        val discarded=ByteArray(3000)
        assertEquals(3000,q.drain(1,discarded,0,discarded.size).count)
        assertArrayEquals(a.copyOfRange(0,3000),discarded)
        assertEquals(TransferStatus.OK,q.offer(1,b,0,b.size).status)
        assertEquals(3500,q.retainedPayloadBytes)
        // Test-only reflection checks the actual superseded array, not just the metric.
        val field=UsbTransport::class.java.getDeclaredField("payload").apply { isAccessible=true }
        val old=field.get(q) as ByteArray
        assertEquals(TransferStatus.OK,q.offer(1,c,0,c.size).status)
        assertEquals(7000,q.retainedPayloadBytes)
        assertTrue(old.all { it==0.toByte() })
        val out=ByteArray(5500)
        assertEquals(5500,q.drain(1,out,0,out.size).count)
        assertArrayEquals(a.copyOfRange(3000,3500)+b+c,out)
        val active=field.get(q) as ByteArray
        q.close(1)
        assertTrue(active.all { it==0.toByte() })
        assertNull(field.get(q))
    }
    @Test fun growthCapsAtNonPowerOfTwoAndRejectionDoesNotGrow() {
        val q=UsbTransport(10000)
        q.start(1)
        val src=ByteArray(10000){7}
        assertEquals(TransferStatus.OK,q.offer(1,src,0,6000).status)
        assertEquals(6000,q.retainedPayloadBytes)
        assertEquals(TransferStatus.FULL,q.offer(1,src,0,4001).status)
        assertEquals(6000,q.retainedPayloadBytes)
        assertEquals(6000,q.queued)
        assertEquals(TransferStatus.OK,q.offer(1,src,6000,4000).status)
        assertEquals(10000,q.retainedPayloadBytes)
        val out=ByteArray(10000)
        assertEquals(10000,q.drain(1,out,0,out.size).count)
        assertArrayEquals(src,out)
    }
    @Test fun initialFloorAndSmallSessionChurn() {
        val q=UsbTransport(65536)
        val bytes=byteArrayOf(42)
        val out=ByteArray(1)
        repeat(1000) { i ->
            val g=i+1L
            assertEquals(TransferStatus.OK,q.start(g))
            assertEquals(0,q.retainedPayloadBytes)
            assertEquals(TransferStatus.OK,q.offer(g,bytes,0,1).status)
            assertEquals(1024,q.retainedPayloadBytes)
            assertEquals(1,q.drain(g,out,0,1).count)
            assertArrayEquals(bytes,out)
            assertEquals(TransferStatus.OK,q.close(g))
            assertEquals(0,q.retainedPayloadBytes)
        }
    }
}
