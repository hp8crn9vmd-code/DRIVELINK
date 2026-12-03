package com.drivelink.foundation.storage

import com.drivelink.foundation.diagnostics.DiagnosticEvent
import com.drivelink.foundation.diagnostics.DiagnosticJournal
import com.drivelink.foundation.car.PortraitLayoutOwner
import com.drivelink.foundation.car.Grant
import com.drivelink.foundation.car.LayoutStatus
import com.drivelink.foundation.car.Motion
import com.drivelink.foundation.usb.CleanDetach
import com.drivelink.foundation.usb.UsbController
import com.drivelink.foundation.usb.UsbPhase

// Serialized offline LAB coordinator. Caller supplies fresh synthetic observations,
// never real vehicle identity or Android grants. No launch, projection or auto resume.
internal class LocalRecoveryRoute(
    private val usb: UsbController,
    private val store: LocalHintStore,
    private val displayOwner: PortraitLayoutOwner,
    private val journal: DiagnosticJournal? = null
) {
    private data class Saved(val generation: Long, val token: Long, val record: HintRecordToken)
    private var saved: Saved? = null
    private var detached: CleanDetach? = null

    private fun eligible(
        g: Long, t: Long, consent: Boolean, platformGrant: Boolean,
        display: Grant, motion: Motion, parkedFresh: Boolean, oem: Boolean,
        app: HintApp
    ): Boolean {
        if (!usb.permitsHistoricalHint(g,t,consent,platformGrant)) return false
        if (oem || display.generation != g || !displayOwner.matchesCurrentGrant(display)) return false
        val layout = displayOwner.layout(motion,parkedFresh,false)
        return layout.status == LayoutStatus.READY &&
            layout.tiles.any { it.app.name == app.name && it.previewEligible }
    }

    fun savePreview(
        g: Long, t: Long, app: HintApp, consent: Boolean, platformGrant: Boolean,
        display: Grant, motion: Motion, parkedFresh: Boolean, oem: Boolean
    ): Boolean {
        if (g != usb.snapshot.generation) return false // stale event, no mutation
        if (!eligible(g,t,consent,platformGrant,display,motion,parkedFresh,oem,app)) {
            revoke()
            return false
        }
        revoke()
        val record = store.save(app)
        saved = Saved(g,t,record)
        return true
    }

    // Only an observed detach of the saved generation opens the historical route.
    // Replacement without an observed detach, fault or revocation is not recovery.
    fun observeDisconnect(g: Long): Boolean {
        val current = saved ?: return false
        if (g != current.generation || usb.snapshot.generation != g) return false
        if (usb.snapshot.phase != UsbPhase.IDLE) return false
        val proof = usb.cleanDetach
        if (proof == null || proof.generation != g || proof.token != current.token) {
            revoke()
            return false
        }
        detached = proof
        return true
    }

    fun recoverPreview(
        g: Long, t: Long, consent: Boolean, platformGrant: Boolean,
        display: Grant, motion: Motion, parkedFresh: Boolean, oem: Boolean
    ): HistoricalHint? {
        if (g != usb.snapshot.generation) return null
        val current = saved ?: return null
        if (detached == null || detached !== usb.cleanDetach || current.generation == Long.MAX_VALUE ||
            g != current.generation + 1 || t != current.token ||
            !usb.permitsHistoricalHint(g,t,consent,platformGrant) ||
            display.generation != g || oem) {
            journal?.record(DiagnosticEvent.RECOVERY_REJECTED)
            revoke()
            return null
        }
        saved = null
        detached = null
        // Consume and delete before current preview eligibility is evaluated.
        val hint = try { store.consumeOwned(current.record) } catch (failure: Exception) {
            journal?.record(DiagnosticEvent.RECOVERY_REJECTED)
            if (store.cleanupPending()) journal?.record(DiagnosticEvent.CLEANUP_FAILED)
            throw failure
        }
        val offered = hint?.takeIf {
            eligible(g,t,consent,platformGrant,display,motion,parkedFresh,oem,it.app)
        }
        journal?.record(if (offered != null) DiagnosticEvent.RECOVERY_OFFERED
            else DiagnosticEvent.RECOVERY_REJECTED)
        return offered
    }

    // Caller must dispatch current authority loss / explicit user deletion.
    // Never retain a historical scope when cleanup fails.
    fun revoke() {
        val record = saved?.record
        saved = null
        detached = null
        try { store.clearOwned(record) } catch (failure: Exception) {
            journal?.record(DiagnosticEvent.CLEANUP_FAILED)
            throw failure
        }
    }

    fun purgeExpired(): Boolean = try {
        val purged = store.purgeExpired()
        if (purged) { saved = null; detached = null }
        purged
    } catch (failure: Exception) {
        saved = null
        detached = null
        if (store.cleanupPending()) journal?.record(DiagnosticEvent.CLEANUP_FAILED)
        throw failure
    }
}
