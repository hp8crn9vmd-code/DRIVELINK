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
    @Test fun terminalCloseWipesQueuedPayloadAndRejectsAllLaterOperations() {
        val c=UsbController(8)
        ready(c,1,1)
        assertEquals(TransferStatus.OK,c.offer(1,7,true,true,byteArrayOf(1,2,3)).status)
        assertEquals(8,c.retainedPayloadBytes)
        c.close()
        assertTrue(c.closed)
        assertEquals(0,c.queued)
        assertEquals(0,c.retainedPayloadBytes)
        assertEquals(UsbPhase.IDLE,c.snapshot.phase)
        assertNull(c.cleanDetach)
        assertFalse(c.permitsHistoricalHint(1,7,true,true))
        assertEquals(DiscoveryResult.STALE,c.scan(2,listOf(a)))
        assertEquals(PermissionStatus.STALE,c.authorize(1,7,2,true,true).status)
        assertEquals(UsbResult.STALE,c.open(1,7,true,true,true))
        assertEquals(TransferStatus.STALE,c.offer(1,7,true,true,byteArrayOf(9)).status)
        assertEquals(TransferStatus.STALE,c.drain(1,7,true,true,ByteArray(8)).status)
        assertNull(c.transportFault(1,7,2,RetryCause.TRANSPORT))
        repeat(10000) { c.close() }
        assertEquals(0,c.retainedPayloadBytes)
    }

    @Test fun terminalCloseRevokesPendingPermissionAndRetry() {
        val pending=UsbController()
        pending.scan(1,listOf(a))
        val permission=pending.authorize(1,7,1,true,false).ticket!!
        pending.close()
        assertEquals(PermissionStatus.STALE,pending.complete(permission,2,true,true))
        assertEquals(UsbPhase.IDLE,pending.snapshot.phase)

        val faulted=UsbController()
        ready(faulted,1,1)
        val retry=faulted.transportFault(1,7,2,RetryCause.TIMEOUT)!!
        faulted.close()
        assertEquals(UsbResult.STALE,faulted.retryConnection(retry,retry.due,a,true,true))
        assertNull(faulted.transportFault(1,7,retry.due,RetryCause.TIMEOUT))
        assertEquals(UsbPhase.IDLE,faulted.snapshot.phase)
    }

    @Test fun disposalClearsCleanDetachAndDoesNotAuthorizeRecovery() {
        val c=UsbController()
        ready(c,1,1)
        c.scan(2,emptyList())
        assertNotNull(c.cleanDetach)
        c.close()
        assertNull(c.cleanDetach)
        assertEquals(DiscoveryResult.STALE,c.scan(3,listOf(a)))
        assertFalse(c.permitsHistoricalHint(1,7,true,true))
    }

    @Test fun oneThousandIndependentOwnerLifecyclesReleasePayload() {
        repeat(1000) {
            val c=UsbController(4096)
            ready(c,1,1)
            assertEquals(TransferStatus.OK,c.offer(1,7,true,true,ByteArray(4096){7}).status)
            assertEquals(4096,c.retainedPayloadBytes)
            c.close()
            assertEquals(0,c.retainedPayloadBytes)
            assertEquals(0,c.queued)
            assertNull(c.cleanDetach)
            assertEquals(UsbPhase.IDLE,c.snapshot.phase)
            assertEquals(DiscoveryResult.STALE,c.scan(2,listOf(a)))
        }
    }
    @Test fun retiredControllerPermissionTicketCannotAuthorizeNewOwner() {
        val old=UsbController()
        old.scan(1,listOf(a),0)
        val foreign=old.authorize(1,7,0,true,false).ticket!!
        old.close()
        val current=UsbController()
        current.scan(1,listOf(a),0)
        val ticket=current.authorize(1,7,0,true,false).ticket!!
        assertEquals(foreign,ticket)
        assertEquals(PermissionStatus.STALE,current.complete(foreign,99999,false,false))
        assertEquals(PermissionStatus.STALE,current.complete(ticket.copy(),1,true,true))
        assertEquals(UsbPhase.DISCOVERED,current.snapshot.phase)
        assertEquals(PermissionStatus.GRANTED,current.complete(ticket,1,true,true))
        assertEquals(UsbResult.ACCEPTED,current.open(1,7,true,true,true))
    }
    @Test fun retiredRetryTicketCannotResumeOrCancelNewOwner() {
        val old=UsbController()
        ready(old,1,1)
        val foreign=old.transportFault(1,7,1,RetryCause.TIMEOUT)!!
        old.close()
        val current=UsbController()
        ready(current,1,1)
        val ticket=current.transportFault(1,7,1,RetryCause.TIMEOUT)!!
        assertEquals(foreign,ticket)
        assertEquals(UsbResult.UNAVAILABLE,current.retryConnection(foreign,99999,a,false,false))
        assertEquals(UsbResult.UNAVAILABLE,current.retryConnection(foreign,ticket.due,a,true,true))
        assertEquals(UsbResult.UNAVAILABLE,current.retryConnection(ticket.copy(),ticket.due,a,true,true))
        assertEquals(UsbPhase.FAULT,current.snapshot.phase)
        assertEquals(UsbResult.ACCEPTED,current.retryConnection(ticket,ticket.due,a,true,true))
        assertEquals(2L,current.snapshot.generation)
        assertEquals(UsbPhase.DISCOVERED,current.snapshot.phase)
    }
    @Test fun currentOpenFaultWithInvalidClockClearsPayloadAndBlocksRetry() {
        for(cause in listOf(RetryCause.TIMEOUT,RetryCause.TRANSPORT))
            for(time in listOf(0L,Long.MIN_VALUE,Long.MAX_VALUE)) {
                val c=UsbController(4096)
                ready(c,1,1)
                assertEquals(TransferStatus.OK,c.offer(1,7,true,true,ByteArray(4096){9}).status)
                assertNull(c.transportFault(1,7,time,cause))
                assertEquals(UsbPhase.FAULT,c.snapshot.phase)
                assertEquals(0,c.queued)
                assertEquals(0,c.retainedPayloadBytes)
                assertNull(c.cleanDetach)
                assertFalse(c.permitsHistoricalHint(1,7,true,true))
                assertNull(c.transportFault(1,7,2,cause))
                assertEquals(TransferStatus.CLOSED,c.offer(1,7,true,true,byteArrayOf(1)).status)
                assertEquals(DiscoveryResult.EMPTY,c.scan(2,emptyList(),2))
                ready(c,3,2)
                assertEquals(0,c.queued)
                c.close()
            }
    }

    @Test fun staleFaultCannotCancelCurrentPendingRetryOrCloseNewGeneration() {
        val c=UsbController(8)
        ready(c,1,1)
        val ticket=c.transportFault(1,7,2,RetryCause.TIMEOUT)!!
        assertNull(c.transportFault(1,7,1,RetryCause.TRANSPORT))
        assertEquals(UsbResult.ACCEPTED,c.retryConnection(ticket,ticket.due,a,true,true))
        assertEquals(PermissionStatus.GRANTED,c.authorize(2,7,ticket.due,true,true).status)
        assertEquals(UsbResult.ACCEPTED,c.open(2,7,true,true,true))
        assertEquals(TransferStatus.OK,c.offer(2,7,true,true,byteArrayOf(1,2)).status)
        assertNull(c.transportFault(1,7,Long.MAX_VALUE,RetryCause.TIMEOUT))
        assertEquals(UsbPhase.OPEN,c.snapshot.phase)
        assertEquals(2,c.queued)
        c.close()
    }
    @Test fun currentRetryWithChangedCandidateCannotReviveOldSelection() {
        for (observed in listOf(Candidate(8,UsbMode.ACCESSORY),Candidate(7,UsbMode.HOST),
                Candidate(7,UsbMode.UNKNOWN),Candidate(0,UsbMode.ACCESSORY)))
            for (clock in listOf(0L,251L,252L,Long.MAX_VALUE)) {
                val c=UsbController(8)
                ready(c,1,1)
                assertEquals(TransferStatus.OK,c.offer(1,7,true,true,byteArrayOf(3,4)).status)
                val ticket=c.transportFault(1,7,1,RetryCause.TIMEOUT)!!
                assertEquals(251L,ticket.due)
                assertEquals(UsbResult.STALE,c.retryConnection(ticket,clock,observed,true,true))
                assertEquals(UsbResult.UNAVAILABLE,c.retryConnection(ticket,ticket.due,a,true,true))
                assertNull(c.transportFault(1,7,252,RetryCause.TRANSPORT))
                assertEquals(UsbPhase.FAULT,c.snapshot.phase)
                assertEquals(0,c.queued)
                assertEquals(0,c.retainedPayloadBytes)
                assertNull(c.cleanDetach)
                assertFalse(c.permitsHistoricalHint(1,7,true,true))
                assertEquals(DiscoveryResult.DUPLICATE,c.scan(2,listOf(a),253))
                assertEquals(UsbPhase.FAULT,c.snapshot.phase)
                assertEquals(DiscoveryResult.EMPTY,c.scan(3,emptyList(),254))
                assertEquals(DiscoveryResult.SELECTED,c.scan(4,listOf(a),255))
                assertEquals(UsbPhase.DISCOVERED,c.snapshot.phase)
                assertEquals(UsbResult.UNAVAILABLE,c.open(2,7,true,true,true))
                assertEquals(PermissionStatus.GRANTED,c.authorize(2,7,255,true,true).status)
                assertEquals(UsbResult.ACCEPTED,c.open(2,7,true,true,true))
                assertEquals(UsbResult.STALE,c.retryConnection(ticket,256,observed,false,false))
                assertEquals(UsbPhase.OPEN,c.snapshot.phase)
                c.close()
            }
    }

    @Test fun foreignOrCopiedRetryWithChangedCandidateCannotCancelCurrentRetry() {
        val old=UsbController()
        ready(old,1,1)
        val foreign=old.transportFault(1,7,1,RetryCause.TIMEOUT)!!
        old.close()
        val c=UsbController()
        ready(c,1,1)
        val ticket=c.transportFault(1,7,1,RetryCause.TIMEOUT)!!
        val different=Candidate(8,UsbMode.ACCESSORY)
        assertEquals(foreign,ticket)
        for (other in listOf(foreign,ticket.copy())) {
            assertEquals(UsbResult.STALE,c.retryConnection(other,Long.MAX_VALUE,different,false,false))
            assertEquals(UsbPhase.FAULT,c.snapshot.phase)
        }
        assertEquals(UsbResult.ACCEPTED,c.retryConnection(ticket,ticket.due,a,true,true))
        assertEquals(2L,c.snapshot.generation)
        assertEquals(UsbPhase.DISCOVERED,c.snapshot.phase)
        c.close()
    }
}
