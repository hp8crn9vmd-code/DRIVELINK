package com.drivelink.foundation.phone

import java.util.Locale
import org.junit.Assert.*
import org.junit.Test

class FirstSetupTest {
    @Test fun successFollowsEveryStepAndStops() {
        var s = SetupState()
        for (step in SetupStep.values()) {
            assertEquals(step, s.step)
            assertNull(s.failure)
            val v = FirstSetup.present(s, Locale.US)
            assertFalse(v.realConnection)
            assertFalse(v.profilePersisted)
            assertFalse(v.settingsApplied)
            assertEquals(step != SetupStep.READY, v.canAdvance)
            s = FirstSetup.reduce(s, SetupEvent.SUCCESS)
        }
        assertEquals(SetupStep.READY, s.step)
        assertEquals(s, FirstSetup.reduce(s, SetupEvent.FAILURE))
    }

    @Test fun everyFailureBlocksProgressUntilExplicitRetry() {
        for (step in SetupStep.values().dropLast(1)) {
            val failed = FirstSetup.reduce(SetupState(step), SetupEvent.FAILURE)
            assertEquals(SetupFailure.values()[step.ordinal], failed.failure)
            assertEquals(failed, FirstSetup.reduce(failed, SetupEvent.SUCCESS))
            assertEquals(failed, FirstSetup.reduce(failed, SetupEvent.FAILURE))
            val v = FirstSetup.present(failed, Locale.US)
            assertFalse(v.canAdvance)
            assertFalse(v.canFail)
            assertTrue(v.canRetry)
            assertEquals(SetupState(), FirstSetup.reduce(failed, SetupEvent.RETRY))
        }
    }

    @Test fun detachClearsEveryStateIncludingFailuresAndCompletion() {
        for (step in SetupStep.values()) {
            val state = SetupState(step)
            for (s in listOf(state, FirstSetup.reduce(state, SetupEvent.FAILURE))) {
                assertEquals(SetupState(), FirstSetup.reduce(s, SetupEvent.DETACH))
            }
            assertEquals(state, FirstSetup.reduce(state, SetupEvent.RETRY))
        }
    }

    @Test fun allDisplayedStatesAreBilingualAndNeverClaimHardware() {
        for (step in SetupStep.values()) {
            for (s in listOf(SetupState(step), FirstSetup.reduce(SetupState(step), SetupEvent.FAILURE))) {
                val en = FirstSetup.present(s, Locale.US)
                val ar = FirstSetup.present(s, Locale.forLanguageTag("ar-JO"))
                assertNotEquals(en.title, ar.title)
                assertNotEquals(en.detail, ar.detail)
                for (v in listOf(en, ar)) {
                    assertTrue(v.title.isNotBlank() && v.detail.isNotBlank())
                    assertFalse(v.realConnection || v.profilePersisted || v.settingsApplied)
                }
            }
        }
    }
}
