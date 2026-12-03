package com.drivelink.foundation.diagnostics

import com.drivelink.foundation.usb.Candidate
import com.drivelink.foundation.usb.UsbController
import com.drivelink.foundation.usb.UsbMode

// One LAB view, serialized on its owner thread; no Activity or View reference.
internal class DiagnosticViewOwner(
    private val factory: (DiagnosticJournal) -> UsbController = { UsbController(journal = it) }
) {
    private val journal = DiagnosticJournal()
    private val session = DiagnosticSession(journal)
    private var controller: UsbController? = null
    private var sequence = 0L
    private var selected = false

    val active get() = session.active
    val recording get() = session.recording

    fun expose(visible: Boolean) {
        if (visible) session.enter()
        else {
            session.leave()
            release()
        }
    }

    // Attachment and window focus are insufficient if this view or an
    // ancestor is hidden. No prior consent survives any exposure loss.
    fun syncExposure(attached: Boolean, windowVisible: Boolean, shown: Boolean, focused: Boolean) =
        expose(attached && windowVisible && shown && focused)

    fun enable(explicitConsent: Boolean): Boolean {
        if (!explicitConsent) {
            disable()
            return false
        }
        return session.enable(true)
    }

    fun disable() {
        session.disable()
        release()
    }

    fun clear() = session.clear()
    fun summary() = session.summary()

    fun scan(): Boolean {
        if (!recording || sequence >= Long.MAX_VALUE - 1001) return false
        val current = controller ?: factory(journal).also { controller = it }
        selected = !selected
        current.scan(++sequence, if (selected) listOf(Candidate(1, UsbMode.ACCESSORY)) else emptyList())
        return true
    }

    private fun release() {
        val old = controller
        controller = null
        sequence = 0L
        selected = false
        old?.close()
    }
}
