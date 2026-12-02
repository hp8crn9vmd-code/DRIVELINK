package com.drivelink.foundation.settings
import org.junit.Assert.*
import org.junit.Test
class SettingsControlPresenterTest {
    @Test fun sharedVectors() {
        val input=javaClass.classLoader!!.getResourceAsStream("control-vectors.tsv")!!
        input.bufferedReader(Charsets.UTF_8).useLines { lines ->
            lines.forEach { line ->
                val v=line.split('\t')
                assertEquals(7,v.size)
                val p=SettingsControlPresenter.present(ControlFacts(
                    ControlRole.values().single { it.id==v[0] },
                    v[1]=="1",v[2]=="1",v[3]=="1",v[4]=="1",v[5]=="1"))
                assertEquals(v[6],p.status.id)
                assertEquals(v[6]=="local-ready",p.enabled)
                assertFalse(p.actualVehicleControlVerified)
            }
        }
    }
    @Test fun exhaustiveNonWritableCannotEnable() {
        for(role in ControlRole.values())
            for(mask in 0..15) {
                val p=SettingsControlPresenter.present(ControlFacts(role,false,
                    mask and 1!=0,mask and 2!=0,mask and 4!=0,mask and 8!=0))
                assertFalse(p.enabled)
            }
    }
}
