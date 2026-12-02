package com.drivelink.foundation.settings

// Pure JVM/LAB presentation model. No Android adapter, control or measurement.
internal enum class MetricKey(val id:String, val unit:String, val rational:Boolean, val low:Long, val high:Long) {
    PRODUCED_FPS("video.produced_fps","frames/s",true,0,Long.MAX_VALUE),
    DELIVERED_FPS("video.delivered_fps","frames/s",true,0,Long.MAX_VALUE),
    PRESENTED_FPS("video.presented_fps","frames/s",true,0,Long.MAX_VALUE),
    PAYLOAD_RATE("performance.payload_rate","bit/s",true,0,Long.MAX_VALUE),
    PRESENTATION_LATENCY("performance.presentation_latency","ms",true,0,Long.MAX_VALUE),
    CPU("performance.cpu","permille",false,0,1000),
    MEMORY("performance.memory","bytes",false,0,Long.MAX_VALUE),
    THERMAL("performance.thermal","android-thermal-status",false,0,6),
    POWER("performance.power","mW",false,0,1000000),
    AV_SYNC("diagnostics.av_sync","ms",false,-Long.MAX_VALUE,Long.MAX_VALUE)
}

internal sealed class MetricState {
    object Unknown:MetricState()
    data class Lab(val numerator:Long,val denominator:Long=1):MetricState() {
        init { require(denominator>0 && numerator!=Long.MIN_VALUE) }
    }
}

internal object MeasurementPresenter {
    private fun gcd(a:Long,b:Long):Long {
        var x=kotlin.math.abs(a); var y=b
        while(y!=0L) { val r=x%y; x=y; y=r }
        return x
    }

    fun token(key:MetricKey,state:MetricState):String = when(state) {
        MetricState.Unknown -> "unknown"
        is MetricState.Lab -> {
            require(key.rational || state.denominator==1L)
            val n=java.math.BigInteger.valueOf(state.numerator)
            val d=java.math.BigInteger.valueOf(state.denominator)
            require(n>=java.math.BigInteger.valueOf(key.low)*d &&
                    n<=java.math.BigInteger.valueOf(key.high)*d)
            val g=gcd(state.numerator,state.denominator)
            val a=state.numerator/g; val b=state.denominator/g
            "lab:"+if(b==1L) a.toString() else "$a/$b"
        }
    }
    fun actualMeasured(state:MetricState):Nothing? = when(state) {
        MetricState.Unknown -> null
        is MetricState.Lab -> null
    }
}
