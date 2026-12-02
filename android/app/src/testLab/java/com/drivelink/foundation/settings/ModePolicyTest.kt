package com.drivelink.foundation.settings
import org.junit.Assert.*
import org.junit.Test
class ModePolicyTest {
    @Test fun sharedVectors() {
        val input=javaClass.classLoader!!.getResourceAsStream("mode-vectors.tsv")!!
        input.bufferedReader(Charsets.UTF_8).useLines { lines ->
            lines.forEach { line ->
                val (id,auto,manual)=line.split('\t')
                val p=ModePolicy.permissions(LabMode.values().single { it.id==id })
                assertEquals(auto=="1",p.autoProposal)
                assertEquals(manual=="1",p.manualIntent)
                assertTrue(p.safetyMonitoringRequired)
                assertFalse(p.vehicleDispatchAuthorized)
            }
        }
    }
    @Test fun staleOrMissingScopeIsSafe() {
        for(mode in LabMode.values()) {
            assertEquals(LabMode.SAFE,ModePolicy.effective(mode,false))
            assertEquals(mode,ModePolicy.effective(mode,true))
        }
        assertEquals(LabMode.SAFE,ModePolicy.effective(null,true))
    }
}
