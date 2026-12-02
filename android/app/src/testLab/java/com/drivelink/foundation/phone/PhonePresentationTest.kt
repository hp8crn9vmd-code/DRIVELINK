package com.drivelink.foundation.phone

import java.util.Locale
import org.junit.Assert.*
import org.junit.Test

class PhonePresentationTest {
    @Test fun everyScenarioRemainsOffline() {
        for (locale in listOf(Locale.US, Locale.forLanguageTag("ar-JO"))) {
            for (fixture in PhoneFixture.values()) {
                val view = PhonePresentation.present(fixture, locale)
                assertFalse(view.realConnection)
                assertFalse(view.settingsWritable)
                assertEquals(PhonePage.values().size, view.panels.size)
                assertTrue(view.panels.all { it.title.isNotBlank() && it.body.isNotBlank() })
                assertEquals(4, view.panels[2].body.lines().size)
            }
        }
    }

    @Test fun statesAreDistinctAndLocalized() {
        for (locale in listOf(Locale.US, Locale.forLanguageTag("ar-JO"))) {
            val states = PhoneFixture.values().map { PhonePresentation.present(it, locale).panels[1].body }
            assertEquals(5, states.toSet().size)
        }
        val en = PhonePresentation.present(PhoneFixture.DENIED, Locale.US)
        val ar = PhonePresentation.present(PhoneFixture.DENIED, Locale.forLanguageTag("ar-JO"))
        assertTrue(en.panels[1].body.contains("denied"))
        assertTrue(ar.panels[1].body.contains("رفض"))
        assertTrue(en.panels[2].body.lines().all { it.contains("Unknown") })
        assertTrue(ar.panels[2].body.lines().all { it.contains("غير معروف") })
    }

    @Test fun reconnectDoesNotClaimRealConnection() {
        val view = PhonePresentation.present(PhoneFixture.RECONNECT, Locale.US)
        assertTrue(view.panels[1].body.contains("Simulated reconnection"))
        assertFalse(view.realConnection)
        assertTrue(view.panels[3].body.contains("No physical measurements"))
    }
}
