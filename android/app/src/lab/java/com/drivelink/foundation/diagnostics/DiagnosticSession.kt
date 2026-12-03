package com.drivelink.foundation.diagnostics

// One visible LAB view owns this consent. No saved state or automatic re-enable.
internal class DiagnosticSession(private val journal: DiagnosticJournal) {
    var active: Boolean = false
        private set
    var recording: Boolean = false
        private set

    fun enter() {
        if (!active) {
            journal.setEnabled(false)
            recording = false
            active = true
        }
    }
    fun enable(explicitConsent: Boolean): Boolean {
        // An explicit refusal also retires prior consent, even if the view remains visible.
        if (!explicitConsent) {
            disable()
            return false
        }
        if (!active) return false
        journal.setEnabled(true)
        recording = true
        return true
    }
    fun disable() {
        recording = false
        journal.setEnabled(false)
    }
    fun clear() { journal.clear() }
    fun leave() {
        active = false
        disable()
    }
    fun summary(): String = journal.summary()
}
