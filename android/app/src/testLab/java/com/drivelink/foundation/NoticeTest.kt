package com.drivelink.foundation
import org.junit.Test
import org.junit.Assert.*
class NoticeTest {
    @Test fun labNotice() {
        assertTrue(EnvironmentNotice.text.contains("DL_LAB_FIXTURE_ONLY"))
        assertFalse(EnvironmentNotice.text.contains("DL_ROAD_DISABLED"))
    }
}
