package com.drivelink.foundation.diagnostics

import org.junit.Assert.*
import org.junit.Test

class DiagnosticSessionTest {
    @Test fun explicitConsentRequiresActiveView() {
        val journal=DiagnosticJournal()
        val session=DiagnosticSession(journal)
        assertFalse(session.enable(true))
        session.enter()
        assertFalse(session.enable(false))
        assertFalse(session.recording)
        assertTrue(session.enable(true))
        journal.record(DiagnosticEvent.USB_SELECTED)
        assertTrue(session.summary().contains("USB_SELECTED"))
    }
    @Test fun reentryNeverReenablesOrRestores() {
        val j=DiagnosticJournal(); val s=DiagnosticSession(j)
        s.enter(); s.enable(true); j.record(DiagnosticEvent.USB_SELECTED)
        s.leave()
        assertFalse(s.active); assertFalse(s.recording)
        j.record(DiagnosticEvent.USB_REJECTED)
        s.enter()
        assertFalse(s.recording)
        assertTrue(s.enable(true))
        assertFalse(s.summary().contains("USB_"))
    }
    @Test fun explicitDisableAndClearAreDistinct() {
        val j=DiagnosticJournal(); val s=DiagnosticSession(j)
        s.enter(); s.enable(true); j.record(DiagnosticEvent.GRANT_DENIED)
        s.clear()
        assertTrue(s.recording)
        assertFalse(s.summary().contains("GRANT_DENIED"))
        j.record(DiagnosticEvent.USB_EMPTY)
        assertTrue(s.summary().contains("USB_EMPTY"))
        s.disable()
        assertFalse(s.recording); assertTrue(s.active)
        assertTrue(s.summary().contains("DISABLED"))
    }
    @Test fun repeatedEnterDoesNotChangeConsent() {
        val j=DiagnosticJournal(); val s=DiagnosticSession(j)
        s.enter(); s.enable(true); j.record(DiagnosticEvent.USB_SELECTED)
        s.enter()
        assertTrue(s.recording)
        assertTrue(s.summary().contains("USB_SELECTED"))
        s.leave(); s.leave()
        assertFalse(s.enable(true))
    }
    @Test fun explicitRefusalRetiresPreviouslyGrantedConsent() {
        val journal = DiagnosticJournal()
        val session = DiagnosticSession(journal)
        session.enter()
        assertTrue(session.enable(true))
        journal.record(DiagnosticEvent.USB_SELECTED)
        assertTrue(session.summary().contains("USB_SELECTED"))
        assertFalse(session.enable(false))
        assertTrue(session.active)
        assertFalse(session.recording)
        assertTrue(session.summary().contains("DISABLED"))
        journal.record(DiagnosticEvent.USB_REJECTED)
        assertFalse(session.enable(false))
        assertTrue(session.enable(true))
        assertFalse(session.summary().contains("USB_"))
    }

    @Test fun independentOwnerStartsDisabled() {
        val j=DiagnosticJournal(); val s=DiagnosticSession(j)
        s.enter(); s.enable(true); j.record(DiagnosticEvent.USB_SELECTED)
        val next=DiagnosticSession(DiagnosticJournal())
        next.enter()
        assertFalse(next.recording)
        assertTrue(next.summary().contains("DISABLED"))
    }
}
