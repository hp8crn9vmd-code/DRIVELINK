package com.drivelink.foundation
import org.junit.Test
import org.junit.Assert.*
class NoticeTest {
    @Test fun roadNotice() {
        assertTrue(EnvironmentNotice.text.contains("DL_ROAD_DISABLED"))
        assertFalse(EnvironmentNotice.text.contains("DL_LAB_FIXTURE_ONLY"))
    }
}
