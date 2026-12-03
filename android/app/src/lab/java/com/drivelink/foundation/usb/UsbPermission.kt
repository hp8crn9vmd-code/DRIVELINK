package com.drivelink.foundation.usb

internal data class PermissionTicket(val generation: Long, val token: Long, val serial: Long, val expires: Long)
internal enum class PermissionStatus { REQUEST, GRANTED, DENIED, PENDING, STALE, INVALID, EXPIRED, BLOCKED }
internal data class PermissionDecision(val status: PermissionStatus, val ticket: PermissionTicket? = null)

// Single owner; platform evidence is simulated, never a real Android grant.
internal class UsbPermission {
    private var serial = 0L
    private var generation = 0L
    private var token = 0L
    private var clock = 0L
    private var pending: PermissionTicket? = null
    private var blocked = false
    fun bind(g: Long, t: Long): Boolean {
        if (g <= generation || t <= 0) return false
        generation = g; token = t; pending = null; blocked = false
        return true
    }
    fun detach(g: Long) {
        if (g == generation) { token = 0; pending = null; blocked = true }
    }
    // Explicit lifecycle/revocation observation for a current synthetic binding.
    // Fresh binding and consent are needed after loss; stale observations do nothing.
    fun authorityLost(g: Long,t: Long): Boolean {
        if (!current(g,t)) return false
        pending = null
        blocked = true
        return true
    }
    private fun current(g: Long,t: Long) = token > 0 && g == generation && t == token
    private fun time(now: Long): Boolean {
        if (now < clock) return false
        clock = now
        return true
    }
    fun begin(g: Long,t: Long,now: Long,consent: Boolean,platformGranted: Boolean): PermissionDecision {
        if (!current(g,t)) return PermissionDecision(PermissionStatus.STALE)
        // Current explicit consent loss is terminal even with a regressed clock.
        if (!consent) {
            time(now)
            pending = null
            blocked = true
            return PermissionDecision(PermissionStatus.BLOCKED)
        }
        if (!time(now)) return PermissionDecision(PermissionStatus.INVALID)
        if (blocked) return PermissionDecision(PermissionStatus.BLOCKED)
        pending?.let {
            if (now >= it.expires) { pending = null; blocked = true; return PermissionDecision(PermissionStatus.EXPIRED) }
            return PermissionDecision(PermissionStatus.PENDING,it)
        }
        if (platformGranted) return PermissionDecision(PermissionStatus.GRANTED)
        if (serial == Long.MAX_VALUE) { blocked = true; return PermissionDecision(PermissionStatus.BLOCKED) }
        if (now > Long.MAX_VALUE - 30000) { blocked = true; return PermissionDecision(PermissionStatus.BLOCKED) }
        val ticket = PermissionTicket(g,t,++serial,now+30000)
        pending = ticket
        return PermissionDecision(PermissionStatus.REQUEST,ticket)
    }
    fun complete(ticket: PermissionTicket,now: Long,consent: Boolean,platformGranted: Boolean): PermissionStatus {
        // Require the exact pending ticket from this owner, not equal fields.
        if (ticket !== pending || !current(ticket.generation,ticket.token)) return PermissionStatus.STALE
        if (!time(now)) {
            if (!consent || !platformGranted) {
                pending = null
                blocked = true
                return PermissionStatus.DENIED
            }
            return PermissionStatus.INVALID
        }
        pending = null
        if (now >= ticket.expires) { blocked = true; return PermissionStatus.EXPIRED }
        if (!consent || !platformGranted) { blocked = true; return PermissionStatus.DENIED }
        return PermissionStatus.GRANTED
    }
    fun mayOpen(g: Long,t: Long,consent: Boolean,platformGranted: Boolean): Boolean =
        current(g,t) && !blocked && pending == null && consent && platformGranted
}
