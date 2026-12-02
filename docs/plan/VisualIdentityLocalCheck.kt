import com.drivelink.foundation.design.VisualIdentity as V
import java.util.Locale
import kotlin.math.abs
fun main() {
    var checks=0
    fun verify(ok:Boolean) { check(ok) { "Failed at assertion ${checks+1}" }; checks++ }
    for (p in listOf(V.dark,V.light)) {
        val ratios = mutableListOf<Double>()
        for (s in listOf(p.background,p.surface)) {
            for (t in listOf(p.text,p.muted,p.accent,p.success,p.warning,p.error)) {
                val ratio=V.contrast(t,s); ratios.add(ratio); verify(ratio>=4.5)
            }
            verify(V.contrast(p.outline,s)>=3.0)
        }
        verify(V.contrast(p.onAccent,p.accent)>=4.5)
        println("Palette min text contrast: ${ratios.minOrNull()}; on-accent: ${V.contrast(p.onAccent,p.accent)}")
    }
    verify(abs(V.contrast(0,0xFFFFFF)-21.0)<0.0001)
    verify(V.contrast(0x123456,0x123456)==1.0)
    verify(V.contrast(0x123456,0xFEDCBA)==V.contrast(0xFEDCBA,0x123456))
    for (rgb in listOf(-1,0x1000000)) {
        verify(runCatching { V.contrast(rgb,0) }.exceptionOrNull() is IllegalArgumentException)
        verify(runCatching { V.contrast(0,rgb) }.exceptionOrNull() is IllegalArgumentException)
    }
    for ((locale,rtl) in listOf("ar" to true,"ar-JO" to true,"en" to false,"en-US" to false)) {
        val l=Locale.forLanguageTag(locale); val d=V.direction(l)
        verify((d==V.Direction.RTL)==rtl)
        verify(V.edge(V.LogicalEdge.START,d)==if(rtl)V.PhysicalEdge.RIGHT else V.PhysicalEdge.LEFT)
        verify(V.edge(V.LogicalEdge.END,d)==if(rtl)V.PhysicalEdge.LEFT else V.PhysicalEdge.RIGHT)
        for(i in V.Icon.values()) verify(V.mirror(i,d)==(rtl && i in listOf(V.Icon.BACK,V.Icon.FORWARD)))
        val expected=if(rtl)listOf("متصل","غير متصل","غير معروف","تحذير","غير مدعوم") else listOf("Connected","Disconnected","Unknown","Warning","Unsupported")
        for((s,t) in V.Status.values().zip(expected)) verify(V.statusLabel(s,l)==t)
    }
    verify(V.minTouchDp==48); verify(V.roadTouchDp==64); verify(V.titleSp>V.bodySp); verify(V.statusSp==14); verify(V.spacingDp==listOf(4,8,12,16,24,32))
    println("PASS: $checks independent assertions")
}
