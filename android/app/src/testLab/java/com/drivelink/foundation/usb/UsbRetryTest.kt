package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
class UsbRetryTest {
    @Test fun budget() {
        val r=UsbRetry(); assertTrue(r.attach(1,0))
        var now=0L
        for(i in 1..3) {
            val t=r.fault(i.toLong(),now,RetryCause.TRANSPORT)!!
            assertEquals(250L shl (i-1),t.due-now)
            assertNull(r.consume(t,t.due-1))
            now=t.due
            assertEquals((i+1).toLong(),r.consume(t,now))
        }
        assertNull(r.fault(4,now,RetryCause.TIMEOUT))
    }
    @Test fun terminalCauses() {
        for(c in listOf(RetryCause.DENIED,RetryCause.REVOKED,RetryCause.UNSUPPORTED,RetryCause.INTERNAL)) {
            val r=UsbRetry(); r.attach(1,0)
            val t=r.fault(1,0,RetryCause.TIMEOUT)!!
            assertNull(r.fault(1,1,c))
            assertNull(r.consume(t,250))
            assertNull(r.fault(1,250,RetryCause.TRANSPORT))
        }
    }
    @Test fun duplicateAndReplay() {
        val r=UsbRetry(); r.attach(1,0)
        val t=r.fault(1,0,RetryCause.TIMEOUT)!!
        assertEquals(t,r.fault(1,1,RetryCause.TRANSPORT))
        assertEquals(2L,r.consume(t,250))
        assertNull(r.consume(t,251))
    }
    @Test fun detach() {
        val r=UsbRetry(); r.attach(1,0)
        val t=r.fault(1,0,RetryCause.TIMEOUT)!!
        r.detach(1); assertNull(r.consume(t,250))
        assertTrue(r.attach(2,250))
        assertNotNull(r.fault(2,250,RetryCause.TIMEOUT))
    }
    @Test fun staleClock() {
        val r=UsbRetry(); r.attach(2,0)
        assertFalse(r.attach(1,9999))
        assertNull(r.fault(1,9999,RetryCause.TIMEOUT))
        assertEquals(251L,r.fault(2,1,RetryCause.TIMEOUT)!!.due)
    }
    @Test fun overflow() {
        val r=UsbRetry(); assertFalse(r.attach(1,Long.MAX_VALUE))
        assertTrue(r.attach(Long.MAX_VALUE,0))
        assertNull(r.fault(Long.MAX_VALUE,0,RetryCause.TIMEOUT))
    }
    @Test fun terminalWithRegressedClockRevokes() {
        val r=UsbRetry(); r.attach(1,10)
        val t=r.fault(1,11,RetryCause.TIMEOUT)!!
        assertNull(r.fault(1,0,RetryCause.REVOKED))
        assertNull(r.consume(t,t.due))
    }
    @Test fun terminalAtMaximumClockRevokes() {
        val r=UsbRetry(); r.attach(1,0)
        val t=r.fault(1,0,RetryCause.TIMEOUT)!!
        assertNull(r.fault(1,Long.MAX_VALUE,RetryCause.DENIED))
        assertNull(r.consume(t,t.due))
    }
    @Test fun exactDeadlineBoundary() {
        val r=UsbRetry(); r.attach(1,0)
        val t=r.fault(1,Long.MAX_VALUE-250,RetryCause.TIMEOUT)!!
        assertEquals(Long.MAX_VALUE,t.due)
        assertEquals(2L,r.consume(t,Long.MAX_VALUE))
        assertNull(r.fault(2,Long.MAX_VALUE,RetryCause.TIMEOUT))
    }
    @Test fun repeatedFaultsReuseOneTicketAndCannotExtendBudget() {
        val r=UsbRetry()
        assertTrue(r.attach(1,0))
        var now=0L
        for (g in 1L..3L) {
            val ticket=r.fault(g,now,RetryCause.TRANSPORT)!!
            repeat(10000) {
                assertSame(ticket,r.fault(g,now,RetryCause.TIMEOUT))
            }
            assertNull(r.consume(ticket,ticket.due-1))
            now=ticket.due
            assertEquals(g+1,r.consume(ticket,now))
            assertNull(r.consume(ticket,now))
        }
        repeat(10000) { assertNull(r.fault(4,now,RetryCause.TRANSPORT)) }
        assertEquals(1750L,now)
    }
    @Test fun foreignAndCopiedTicketsCannotConsumeOrAlterCurrentTicket() {
        val old=UsbRetry()
        assertTrue(old.attach(1,0))
        val foreign=old.fault(1,0,RetryCause.TIMEOUT)!!
        old.detach(1)
        val current=UsbRetry()
        assertTrue(current.attach(1,0))
        val ticket=current.fault(1,0,RetryCause.TIMEOUT)!!
        assertEquals(foreign,ticket)
        assertNotSame(foreign,ticket)
        assertFalse(current.isPending(foreign))
        assertNull(current.consume(foreign,99999))
        assertNull(current.consume(ticket.copy(),250))
        assertTrue(current.isPending(ticket))
        assertEquals(2L,current.consume(ticket,250))
        assertFalse(current.isPending(ticket))
    }
}
