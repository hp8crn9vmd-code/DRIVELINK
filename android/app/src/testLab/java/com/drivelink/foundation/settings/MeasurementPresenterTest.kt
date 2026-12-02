package com.drivelink.foundation.settings
import org.junit.Assert.*
import org.junit.Test

class MeasurementPresenterTest {
    @Test fun sharedVectors() {
        val stream=javaClass.classLoader!!.getResourceAsStream("measurement-vectors.tsv")!!
        stream.bufferedReader(Charsets.UTF_8).useLines { lines ->
            lines.forEach { line ->
                val (id,n,d,expected)=line.split('\t')
                val key=MetricKey.values().single { it.id==id }
                val state=if(n=="-") MetricState.Unknown else MetricState.Lab(n.toLong(),d.toLong())
                assertEquals(expected,MeasurementPresenter.token(key,state))
                assertNull(MeasurementPresenter.actualMeasured(state))
            }
        }
    }
    @Test fun invalidBoundsRejected() {
        for ((key,value) in listOf(MetricKey.CPU to MetricState.Lab(1001),
            MetricKey.PRESENTED_FPS to MetricState.Lab(-1),
            MetricKey.THERMAL to MetricState.Lab(7),MetricKey.MEMORY to MetricState.Lab(1,2))) {
            try { MeasurementPresenter.token(key,value); fail("accepted invalid metric") }
            catch (_:IllegalArgumentException) { }
        }
    }
    @Test fun exactRationalNormalization() {
        assertEquals("lab:500/3",MeasurementPresenter.token(MetricKey.PRESENTED_FPS,MetricState.Lab(1000,6)))
        assertEquals("lab:0",MeasurementPresenter.token(MetricKey.PAYLOAD_RATE,MetricState.Lab(0,3)))
    }
}
