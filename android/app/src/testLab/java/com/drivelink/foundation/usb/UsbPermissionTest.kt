package com.drivelink.foundation.usb
import org.junit.Assert.*
import org.junit.Test
class UsbPermissionTest {
    private fun engine() = UsbPermission().apply { bind(1,7) }
    @Test fun requestAndGrant() {
        val p=engine(); val d=p.begin(1,7,0,true,false)
        assertEquals(PermissionStatus.REQUEST,d.status)
        assertFalse(p.mayOpen(1,7,true,true))
        assertEquals(PermissionStatus.GRANTED,p.complete(d.ticket!!,1,true,true))
        assertTrue(p.mayOpen(1,7,true,true))
        assertFalse(p.mayOpen(1,7,true,false))
    }
    @Test fun existingGrant() {
        val p=engine()
        assertEquals(PermissionStatus.GRANTED,p.begin(1,7,0,true,true).status)
        assertFalse(p.mayOpen(1,7,false,true))
    }
    @Test fun duplicates() {
        val p=engine(); val d=p.begin(1,7,0,true,false)
        for (i in 1L..1000L) assertEquals(d.ticket,p.begin(1,7,i,true,false).ticket)
    }
    @Test fun denialBlocks() {
        val p=engine(); val t=p.begin(1,7,0,true,false).ticket!!
        assertEquals(PermissionStatus.DENIED,p.complete(t,1,true,false))
        assertEquals(PermissionStatus.BLOCKED,p.begin(1,7,2,true,true).status)
        assertFalse(p.mayOpen(1,7,true,true))
    }
    @Test fun staleAfterDetach() {
        val p=engine(); val t=p.begin(1,7,0,true,false).ticket!!
        p.detach(1); p.bind(2,7)
        assertEquals(PermissionStatus.STALE,p.complete(t,99999,true,true))
        assertEquals(PermissionStatus.REQUEST,p.begin(2,7,1,true,false).status)
    }
    @Test fun expiry() {
        val p=engine(); val t=p.begin(1,7,0,true,false).ticket!!
        assertEquals(PermissionStatus.EXPIRED,p.complete(t,30000,true,true))
        assertFalse(p.mayOpen(1,7,true,true))
    }
    @Test fun wrongIdentity() {
        val p=engine()
        assertEquals(PermissionStatus.STALE,p.begin(1,8,0,true,true).status)
        assertFalse(p.mayOpen(1,8,true,true))
    }
    @Test fun replayAndClock() {
        val p=engine(); val t=p.begin(1,7,10,true,false).ticket!!
        assertEquals(PermissionStatus.INVALID,p.complete(t,9,true,true))
        assertEquals(PermissionStatus.GRANTED,p.complete(t,11,true,true))
        assertEquals(PermissionStatus.STALE,p.complete(t,12,true,true))
    }
    @Test fun consentRequired() {
        val p=engine()
        assertEquals(PermissionStatus.BLOCKED,p.begin(1,7,0,false,true).status)
        assertFalse(p.mayOpen(1,7,false,true))
    }
    @Test fun withdrawnConsentRevokesPending() {
        val p=engine(); val t=p.begin(1,7,0,true,false).ticket!!
        assertEquals(PermissionStatus.BLOCKED,p.begin(1,7,1,false,false).status)
        assertEquals(PermissionStatus.STALE,p.complete(t,2,true,true))
        assertFalse(p.mayOpen(1,7,true,true))
        assertTrue(p.bind(2,7))
        assertEquals(PermissionStatus.GRANTED,p.begin(2,7,3,true,true).status)
    }
    @Test fun expiryAtMaximumClock() {
        val p=engine()
        val t=p.begin(1,7,Long.MAX_VALUE-30000,true,false).ticket!!
        assertEquals(Long.MAX_VALUE,t.expires)
        assertEquals(PermissionStatus.EXPIRED,p.complete(t,Long.MAX_VALUE,true,true))
        assertFalse(p.mayOpen(1,7,true,true))
    }
    @Test fun deadlineOverflowBlocksBinding() {
        val p=engine()
        assertEquals(PermissionStatus.BLOCKED,p.begin(1,7,Long.MAX_VALUE-1,true,false).status)
        assertFalse(p.mayOpen(1,7,true,true))
    }
    @Test fun observedForegroundLossRetiresPendingRequest() {
        val p=engine()
        val ticket=p.begin(1,7,0,true,false).ticket!!
        assertTrue(p.authorityLost(1,7))
        assertEquals(PermissionStatus.STALE,p.complete(ticket,1,true,true))
        assertFalse(p.mayOpen(1,7,true,true))
        assertEquals(PermissionStatus.BLOCKED,p.begin(1,7,2,true,true).status)
        assertTrue(p.bind(2,7))
        assertEquals(PermissionStatus.GRANTED,p.begin(2,7,3,true,true).status)
    }
    @Test fun observedRevocationBlocksExistingGrantAndStaleLossDoesNot() {
        val p=engine()
        assertEquals(PermissionStatus.GRANTED,p.begin(1,7,0,true,true).status)
        assertFalse(p.authorityLost(1,8))
        assertTrue(p.mayOpen(1,7,true,true))
        assertTrue(p.authorityLost(1,7))
        assertFalse(p.mayOpen(1,7,true,true))
        assertTrue(p.bind(2,8))
        assertFalse(p.authorityLost(1,7))
        assertTrue(p.mayOpen(2,8,true,true))
    }
    @Test fun identicalFieldsFromAnotherOwnerOrCopyDoNotCompleteOrAdvanceClock() {
        val old=engine()
        val oldTicket=old.begin(1,7,0,true,false).ticket!!
        old.detach(1)
        val current=engine()
        val ticket=current.begin(1,7,0,true,false).ticket!!
        assertEquals(oldTicket,ticket)
        assertNotSame(oldTicket,ticket)
        assertEquals(PermissionStatus.STALE,current.complete(oldTicket,99999,false,false))
        assertEquals(PermissionStatus.STALE,current.complete(ticket.copy(),1,true,true))
        assertFalse(current.mayOpen(1,7,true,true))
        assertSame(ticket,current.begin(1,7,1,true,false).ticket)
        assertEquals(PermissionStatus.GRANTED,current.complete(ticket,2,true,true))
    }
    @Test fun regressedClockCannotPreserveCurrentConsentLoss() {
        val p=engine()
        val ticket=p.begin(1,7,10,true,false).ticket!!
        assertEquals(PermissionStatus.BLOCKED,p.begin(1,7,9,false,false).status)
        assertEquals(PermissionStatus.STALE,p.complete(ticket,11,true,true))
        assertFalse(p.mayOpen(1,7,true,true))
        assertEquals(PermissionStatus.BLOCKED,p.begin(1,7,11,true,true).status)
    }
    @Test fun currentDenialWithRegressedClockRetiresPendingRequest() {
        for ((consent,grant) in listOf(false to true,true to false,false to false)) {
            val p=engine()
            val ticket=p.begin(1,7,10,true,false).ticket!!
            assertEquals(PermissionStatus.DENIED,p.complete(ticket,9,consent,grant))
            assertFalse(p.mayOpen(1,7,true,true))
            assertEquals(PermissionStatus.STALE,p.complete(ticket,11,true,true))
        }
    }
}
