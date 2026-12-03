package com.drivelink.foundation.usb

import com.drivelink.foundation.diagnostics.DiagnosticEvent
import com.drivelink.foundation.diagnostics.DiagnosticJournal

// Identity is controller-owned and valid only across one clean synthetic detach.
internal class CleanDetach internal constructor(val generation: Long, val token: Long)

// Single-owner offline integration. All evidence is synthetic.
internal class UsbController(capacity: Int = 65536, private val journal: DiagnosticJournal? = null) {
    private val lifecycle = UsbLifecycle()
    private val discovery = UsbDiscovery(lifecycle)
    private val permission = UsbPermission()
    private val retry = UsbRetry()
    private val transport = UsbTransport(capacity)
    val snapshot get() = lifecycle.snapshot
    val queued get() = transport.queued
    val retainedPayloadBytes get() = transport.retainedPayloadBytes
    var closed = false
        private set

    // Terminal owner disposal, not a clean disconnect or recovery authorization.
    // Idempotent; no new observations can revive this instance.
    fun close() {
        if (closed) return
        closed = true
        val old = snapshot
        cleanDetach = null
        retry.detach(old.generation)
        permission.detach(old.generation)
        if (old.phase == UsbPhase.OPEN)
            check(transport.close(old.generation) == TransferStatus.OK)
        // Exhaust the discovery sequence and release any selected fixture.
        discovery.invalidate(Long.MAX_VALUE)
    }
    var cleanDetach: CleanDetach? = null
        private set
    fun scan(sequence: Long, candidates: List<Candidate>, now: Long = sequence): DiscoveryResult {
        if (closed) return DiscoveryResult.STALE
        val old = snapshot
        val oldToken = discovery.selected?.token
        val validTime = now >= retryClock && now <= Long.MAX_VALUE-1000
        val result = if (validTime) discovery.scan(sequence,candidates) else discovery.invalidate(sequence)
        when (result) {
            DiscoveryResult.STALE, DiscoveryResult.DUPLICATE -> Unit
            DiscoveryResult.EMPTY -> {
                if (old.phase == UsbPhase.OPEN && oldToken != null)
                    cleanDetach = CleanDetach(old.generation, oldToken)
                else if (old.phase != UsbPhase.IDLE || cleanDetach?.generation != old.generation)
                    cleanDetach = null
            }
            DiscoveryResult.SELECTED -> {
                val proof = cleanDetach
                if (proof == null || old.phase != UsbPhase.IDLE ||
                    old.generation != proof.generation || proof.generation == Long.MAX_VALUE ||
                    snapshot.generation != proof.generation + 1 ||
                    discovery.selected?.token != proof.token) cleanDetach = null
            }
            else -> cleanDetach = null
        }
        if (validTime && result != DiscoveryResult.STALE && sequence != Long.MAX_VALUE) retryClock = now
        if (result != DiscoveryResult.STALE && result != DiscoveryResult.DUPLICATE) {
            retry.detach(old.generation)
            permission.detach(old.generation)
            if (old.phase == UsbPhase.OPEN) check(transport.close(old.generation)==TransferStatus.OK)
            discovery.selected?.let {
                check(permission.bind(snapshot.generation,it.token))
                check(retry.attach(snapshot.generation,now))
            }
        }
        when (result) {
            DiscoveryResult.STALE, DiscoveryResult.DUPLICATE -> Unit
            DiscoveryResult.EMPTY -> journal?.record(DiagnosticEvent.USB_EMPTY)
            DiscoveryResult.SELECTED -> journal?.record(DiagnosticEvent.USB_SELECTED)
            else -> journal?.record(DiagnosticEvent.USB_REJECTED)
        }
        return result
    }
    fun authorize(g: Long,t: Long,now: Long,consent: Boolean,grant: Boolean): PermissionDecision {
        if (!matches(g,t)) return PermissionDecision(PermissionStatus.STALE)
        if (snapshot.phase != UsbPhase.DISCOVERED) return PermissionDecision(PermissionStatus.BLOCKED)
        val d=permission.begin(g,t,now,consent,grant)
        apply(g,d.status)
        return d
    }
    fun complete(ticket: PermissionTicket,now: Long,consent: Boolean,grant: Boolean): PermissionStatus {
        if (!matches(ticket.generation,ticket.token) || snapshot.phase != UsbPhase.DISCOVERED) return PermissionStatus.STALE
        val s=permission.complete(ticket,now,consent,grant)
        apply(ticket.generation,s)
        return s
    }
    private var retryClock = 0L
    fun transportFault(g: Long,t: Long,now: Long,cause: RetryCause): RetryTicket? {
        if (!matches(g,t) || (snapshot.phase != UsbPhase.OPEN && snapshot.phase != UsbPhase.FAULT)) return null
        val retryable = cause == RetryCause.TIMEOUT || cause == RetryCause.TRANSPORT
        val invalidRetryTime = retryable && (now < retryClock || now > Long.MAX_VALUE-250)
        // A current open transport fault still retires payload and authority.
        // Invalid timing cannot schedule a new retry; stale duplicate faults
        // must not cancel a valid pending retry in an already-faulted session.
        if (invalidRetryTime && snapshot.phase == UsbPhase.FAULT) return null
        if (retryable && !invalidRetryTime) retryClock=now
        cleanDetach = null
        if (snapshot.phase==UsbPhase.OPEN) {
            check(transport.close(g)==TransferStatus.OK)
            permission.detach(g)
            check(lifecycle.fault(g)==UsbResult.ACCEPTED)
        }
        journal?.record(DiagnosticEvent.TRANSPORT_FAULT)
        if (invalidRetryTime) {
            retry.detach(g)
            return null
        }
        return retry.fault(g,now,cause)
    }
    fun retryConnection(ticket: RetryTicket,now: Long,observed: Candidate,consent: Boolean,grant: Boolean): UsbResult {
        if (closed) return UsbResult.STALE
        val g=snapshot.generation
        if (ticket.generation!=g || snapshot.phase!=UsbPhase.FAULT) return UsbResult.STALE
        // Only the exact current ticket may act on its observation. A different
        // candidate invalidates the retry, not merely this invocation.
        if (!retry.isPending(ticket))
            return if (observed!=discovery.selected) UsbResult.STALE else UsbResult.UNAVAILABLE
        if (observed!=discovery.selected) {
            retry.detach(g)
            return UsbResult.STALE
        }
        if (!consent || !grant) {
            retry.detach(g)
            return UsbResult.UNAVAILABLE
        }
        if (now<retryClock) return UsbResult.STALE
        val next=retry.consume(ticket,now) ?: return UsbResult.UNAVAILABLE
        retryClock=now
        check(discovery.restart(g,next)==UsbResult.ACCEPTED)
        check(permission.bind(next,observed.token))
        return UsbResult.ACCEPTED
    }
    private fun apply(g: Long,s: PermissionStatus) {
        if (s==PermissionStatus.GRANTED) {
            check(lifecycle.permission(g,true)==UsbResult.ACCEPTED)
            journal?.record(DiagnosticEvent.GRANT_ACCEPTED)
        }
        if (s==PermissionStatus.DENIED || s==PermissionStatus.EXPIRED || s==PermissionStatus.BLOCKED) {
            cleanDetach = null
            retry.detach(g)
            check(lifecycle.permission(g,false)==UsbResult.ACCEPTED)
            journal?.record(DiagnosticEvent.GRANT_DENIED)
        }
    }
    private fun matches(g: Long,t: Long) = !closed && g==snapshot.generation && discovery.selected?.token==t
    // Read-only synthetic eligibility; not a platform permission or launch grant.
    fun permitsHistoricalHint(g: Long, t: Long, consent: Boolean, grant: Boolean): Boolean =
        matches(g,t) && snapshot.phase == UsbPhase.OPEN && permission.mayOpen(g,t,consent,grant)

    fun open(g: Long,t: Long,consent: Boolean,grant: Boolean,acquired: Boolean): UsbResult {
        if (!matches(g,t)) return UsbResult.STALE
        if (snapshot.phase!=UsbPhase.AUTHORIZED) return UsbResult.UNAVAILABLE
        if (!permission.mayOpen(g,t,consent,grant)) {
            cleanDetach = null
            check(lifecycle.opened(g,false)==UsbResult.ACCEPTED)
            retry.detach(g)
            permission.detach(g)
            return UsbResult.UNAVAILABLE
        }
        check(lifecycle.opened(g,acquired)==UsbResult.ACCEPTED)
        if (!acquired) { cleanDetach = null; permission.detach(g); return UsbResult.UNAVAILABLE }
        check(transport.start(g)==TransferStatus.OK)
        return UsbResult.ACCEPTED
    }
    private fun allowed(g: Long,t: Long,consent: Boolean,grant: Boolean): TransferStatus {
        if (!matches(g,t)) return TransferStatus.STALE
        if (snapshot.phase!=UsbPhase.OPEN) return TransferStatus.CLOSED
        if (!permission.mayOpen(g,t,consent,grant)) {
            cleanDetach = null
            check(transport.close(g)==TransferStatus.OK)
            retry.detach(g)
            permission.detach(g)
            check(lifecycle.fault(g)==UsbResult.ACCEPTED)
            journal?.record(DiagnosticEvent.GRANT_DENIED)
            return TransferStatus.CLOSED
        }
        return TransferStatus.OK
    }
    fun offer(g: Long,t: Long,consent: Boolean,grant: Boolean,bytes: ByteArray): Transfer {
        val s=allowed(g,t,consent,grant)
        return if(s==TransferStatus.OK) transport.offer(g,bytes,0,bytes.size) else Transfer(s)
    }
    fun drain(g: Long,t: Long,consent: Boolean,grant: Boolean,bytes: ByteArray): Transfer {
        val s=allowed(g,t,consent,grant)
        return if(s==TransferStatus.OK) transport.drain(g,bytes,0,bytes.size) else Transfer(s)
    }
}
