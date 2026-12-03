package com.drivelink.foundation.diagnostics

import java.util.ArrayDeque
// Closed vocabulary: no raw strings, identifiers, payloads, clocks or exceptions.
internal enum class DiagnosticEvent(val wire: String) {
    USB_EMPTY("USB_EMPTY"), USB_SELECTED("USB_SELECTED"), USB_REJECTED("USB_REJECTED"),
    GRANT_DENIED("GRANT_DENIED"), GRANT_ACCEPTED("GRANT_ACCEPTED"),
    TRANSPORT_FAULT("TRANSPORT_FAULT"), RECOVERY_OFFERED("RECOVERY_OFFERED"),
    RECOVERY_REJECTED("RECOVERY_REJECTED"), CLEANUP_FAILED("CLEANUP_FAILED")
}

/** Process-local, disabled by default. No logging backend or persistent export. */
internal class DiagnosticJournal(private val capacity: Int = 64) {
    init { require(capacity in 1..64) }
    private val events = ArrayDeque<DiagnosticEvent>(capacity)
    private var enabled = false
    private var evicted = 0

    @Synchronized
    fun setEnabled(value: Boolean) {
        if (!value || !enabled) { events.clear(); evicted = 0 }
        enabled = value
    }

    @Synchronized
    fun record(event: DiagnosticEvent) {
        if (!enabled) return
        if (events.size == capacity) {
            events.removeFirst()
            if (evicted < 9999) evicted++
        }
        events.addLast(event)
    }

    @Synchronized
    fun clear() { events.clear(); evicted = 0 }

    @Synchronized
    fun summary(): String {
        if (!enabled) return "DRIVELINK_LAB_DIAGNOSTICS_V1\nDISABLED\n"
        return buildString {
            append("DRIVELINK_LAB_DIAGNOSTICS_V1\n")
            append("EVICTED=").append(evicted).append('\n')
            for (event in events) append(event.wire).append('\n')
        }.also { check(it.length <= 2048) }
    }
}
