package com.drivelink.foundation.usb

internal enum class RetryCause { TIMEOUT, TRANSPORT, DENIED, REVOKED, UNSUPPORTED, INTERNAL }
internal data class RetryTicket(val generation: Long,val attempt: Int,val due: Long)
internal class UsbRetry {
    private var generation=0L
    private var attempt=0
    private var clock=0L
    private var pending: RetryTicket?=null
    private var stopped=true
    fun attach(g: Long,now: Long): Boolean {
        if(g<=generation || now<clock || now>Long.MAX_VALUE-1000) return false
        generation=g; clock=now; attempt=0; pending=null; stopped=false
        return true
    }
    fun fault(g: Long,now: Long,cause: RetryCause): RetryTicket? {
        if(g!=generation || stopped) return null
        // Terminal evidence revokes even when its timestamp is invalid.
        if(cause!=RetryCause.TIMEOUT && cause!=RetryCause.TRANSPORT) {
            pending=null; stopped=true; return null
        }
        if(now<clock) return null
        clock=now
        pending?.let { return it }
        if(attempt>=3 || generation==Long.MAX_VALUE) { stopped=true; return null }
        val delay=250L shl attempt
        if(now>Long.MAX_VALUE-delay) { pending=null; stopped=true; return null }
        val ticket=RetryTicket(g,attempt+1,now+delay)
        pending=ticket
        return ticket
    }
    // A matching numeric generation/deadline from another owner grants nothing.
    fun isPending(ticket: RetryTicket): Boolean = !stopped && ticket === pending

    fun consume(ticket: RetryTicket,now: Long): Long? {
        if(!isPending(ticket) || now<clock || now<ticket.due) return null
        clock=now; pending=null; attempt=ticket.attempt; generation++
        return generation
    }
    fun detach(g: Long) {
        if(g==generation) { pending=null; stopped=true }
    }
}
