package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
import java.util.Random
class UsbTransportTest {
    @Test fun wrapAndPartial() {
        val q=UsbTransport(5); q.start(1)
        q.offer(1,byteArrayOf(1,2,3,4),0,4)
        val out=ByteArray(3); q.drain(1,out,0,3)
        assertArrayEquals(byteArrayOf(1,2,3),out)
        q.offer(1,byteArrayOf(5,6,7,8),0,4)
        val all=ByteArray(5); q.drain(1,all,0,5)
        assertArrayEquals(byteArrayOf(4,5,6,7,8),all)
    }
    @Test fun fullAtomic() {
        val q=UsbTransport(2); q.start(1)
        q.offer(1,byteArrayOf(9),0,1)
        assertEquals(TransferStatus.FULL,q.offer(1,byteArrayOf(1,2),0,2).status)
        assertEquals(1,q.queued)
    }
    @Test fun bounds() {
        val q=UsbTransport(4); q.start(1)
        assertEquals(TransferStatus.INVALID,q.offer(1,ByteArray(2),1,Int.MAX_VALUE).status)
        assertEquals(TransferStatus.INVALID,q.drain(1,ByteArray(2),-1,1).status)
        assertEquals(0,q.queued)
    }
    @Test fun staleAndClose() {
        val q=UsbTransport(4); q.start(1); q.offer(1,byteArrayOf(1),0,1)
        assertEquals(TransferStatus.INVALID,q.start(2))
        assertEquals(TransferStatus.STALE,q.close(2))
        q.close(1); assertEquals(0,q.queued)
        assertEquals(TransferStatus.CLOSED,q.drain(1,ByteArray(1),0,1).status)
        q.start(2)
        assertEquals(TransferStatus.STALE,q.offer(1,byteArrayOf(1),0,1).status)
        assertEquals(TransferStatus.EMPTY,q.drain(2,ByteArray(1),0,1).status)
    }
    @Test fun copyOwnership() {
        val q=UsbTransport(4); q.start(1)
        val a=byteArrayOf(1,2,3); q.offer(1,a,1,2); a.fill(0)
        val b=ByteArray(4); assertEquals(2,q.drain(1,b,1,3).count)
        assertArrayEquals(byteArrayOf(0,2,3,0),b)
    }
    @Test fun zeroLength() {
        val q=UsbTransport(1); q.start(1)
        assertEquals(Transfer(TransferStatus.OK),q.offer(1,ByteArray(0),0,0))
        assertEquals(Transfer(TransferStatus.OK),q.drain(1,ByteArray(0),0,0))
    }
    @Test fun invalidCapacity() {
        for (c in listOf(0,1048577)) {
            try { UsbTransport(c); fail("accepted invalid capacity") } catch (_: IllegalArgumentException) {}
        }
    }
    @Test fun randomizedFifo() {
        val q=UsbTransport(31); q.start(1)
        val ref=java.util.ArrayDeque<Byte>(); val rng=Random(42)
        repeat(10000) {
            val len=rng.nextInt(16)+1
            if (rng.nextBoolean()) {
                val a=ByteArray(len); rng.nextBytes(a)
                val r=q.offer(1,a,0,len)
                if (ref.size+len<=31) { assertEquals(TransferStatus.OK,r.status); a.forEach { ref.add(it) } }
                else assertEquals(TransferStatus.FULL,r.status)
            } else {
                val a=ByteArray(len); val expected=minOf(len,ref.size)
                val r=q.drain(1,a,0,len)
                assertEquals(expected,r.count)
                assertEquals(if(expected==0) TransferStatus.EMPTY else TransferStatus.OK,r.status)
                repeat(expected) { assertEquals(ref.removeFirst(),a[it]) }
            }
            assertEquals(ref.size,q.queued)
        }
    }
    @Test fun fullPreservesBytesAndOrder() {
        val q=UsbTransport(3); q.start(1)
        q.offer(1,byteArrayOf(4,5),0,2)
        assertEquals(Transfer(TransferStatus.FULL),q.offer(1,byteArrayOf(8,9),0,2))
        val out=ByteArray(3){99}
        assertEquals(Transfer(TransferStatus.OK,2),q.drain(1,out,0,3))
        assertArrayEquals(byteArrayOf(4,5,99),out)
    }
    @Test fun staleDrainCannotMutateDestination() {
        val q=UsbTransport(3); q.start(1); q.close(1); q.start(2)
        q.offer(2,byteArrayOf(7),0,1)
        val out=byteArrayOf(99)
        assertEquals(Transfer(TransferStatus.STALE),q.drain(1,out,0,1))
        assertArrayEquals(byteArrayOf(99),out)
        assertEquals(1,q.queued)
    }
    @Test fun maximumGenerationCannotWrap() {
        val q=UsbTransport(1)
        assertEquals(TransferStatus.OK,q.start(Long.MAX_VALUE))
        assertEquals(TransferStatus.OK,q.close(Long.MAX_VALUE))
        for (g in listOf(Long.MIN_VALUE,0L,1L,Long.MAX_VALUE))
            assertEquals(TransferStatus.STALE,q.start(g))
        assertEquals(0,q.queued)
    }
    @Test fun zeroLengthAtEndOfArray() {
        val q=UsbTransport(1); q.start(1)
        val a=byteArrayOf(5)
        assertEquals(Transfer(TransferStatus.OK),q.offer(1,a,1,0))
        assertEquals(Transfer(TransferStatus.OK),q.drain(1,a,1,0))
        assertArrayEquals(byteArrayOf(5),a)
    }
    @Test fun zeroCountStatusValuesAreBoundedImmutableAndCarryNoSessionAuthority() {
        for(status in TransferStatus.values()) {
            val value=Transfer.empty(status)
            assertEquals(Transfer(status),value)
            assertSame(value,Transfer.empty(status))
        }
        val q=UsbTransport(4)
        val bytes=byteArrayOf(1,2,3,4)
        repeat(10000) { index ->
            val g=index+1L
            assertEquals(TransferStatus.OK,q.start(g))
            assertSame(Transfer.empty(TransferStatus.STALE),q.offer(g-1,bytes,0,1))
            assertSame(Transfer.empty(TransferStatus.OK),q.offer(g,bytes,0,0))
            assertSame(Transfer.empty(TransferStatus.EMPTY),q.drain(g,bytes,0,1))
            assertSame(Transfer.empty(TransferStatus.INVALID),q.offer(g,bytes,0,5))
            assertEquals(Transfer(TransferStatus.OK,4),q.offer(g,bytes,0,4))
            assertSame(Transfer.empty(TransferStatus.FULL),q.offer(g,bytes,0,1))
            assertEquals(TransferStatus.OK,q.close(g))
            assertSame(Transfer.empty(TransferStatus.CLOSED),q.offer(g,bytes,0,1))
            assertEquals(0,q.retainedPayloadBytes)
            assertEquals(0,q.queued)
        }
    }
}
