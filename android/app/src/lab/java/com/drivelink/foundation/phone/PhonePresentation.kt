package com.drivelink.foundation.phone

import com.drivelink.foundation.design.VisualIdentity
import java.util.Locale

internal enum class PhoneFixture { EMPTY, DENIED, ERROR, RECONNECT, READY }
internal enum class PhonePage { ONBOARDING, CONNECTION, SETTINGS, DIAGNOSTICS }
internal data class PhonePanel(val title: String, val body: String)
internal data class PhoneView(
    val notice: String,
    val panels: List<PhonePanel>,
    val realConnection: Boolean = false,
    val settingsWritable: Boolean = false
)

// Simulated observations only. Never promote a fixture to live status.
internal object PhonePresentation {
    fun present(fixture: PhoneFixture, locale: Locale): PhoneView {
        val ar = VisualIdentity.direction(locale) == VisualIdentity.Direction.RTL
        fun l(en: String, arabic: String) = if (ar) arabic else en
        val state = when (fixture) {
            PhoneFixture.EMPTY -> l("No simulated USB device", "لا يوجد جهاز USB محاكى")
            PhoneFixture.DENIED -> l("Simulated permission denied", "رفض الإذن في المحاكاة")
            PhoneFixture.ERROR -> l("Simulated transport error", "خطأ نقل في المحاكاة")
            PhoneFixture.RECONNECT -> l("Simulated reconnection", "إعادة اتصال محاكاة")
            PhoneFixture.READY -> l("Simulated handshake ready", "المصافحة المحاكاة جاهزة")
        }
        val unknown = l("Unknown — not measured", "غير معروف — لم يُقَس")
        return PhoneView(
            l("LAB only — no vehicle connection", "مختبر فقط — لا اتصال بالسيارة"),
            listOf(
                PhonePanel(l("Getting started", "البدء"), l("USB-only design. Vehicle operation is disabled.", "التصميم يعتمد على USB فقط. تشغيل السيارة معطل.")),
                PhonePanel(l("Connection", "الاتصال"), state),
                PhonePanel(l("Verified settings", "الإعدادات المتحقق منها"),
                    listOf(l("Requested", "المطلوب"), l("Supported", "المدعوم"), l("Applied", "المطبق"), l("Measured", "المقاس")).joinToString("\n") { "$it: $unknown" }),
                PhonePanel(l("Diagnostics", "التشخيص"), l("No physical measurements or live logs. Scenario only:", "لا قياسات فعلية أو سجلات حية. سيناريو فقط:") + "\n" + state)
            )
        )
    }
}
