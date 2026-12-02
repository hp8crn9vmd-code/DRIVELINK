package com.drivelink.foundation.phone

import com.drivelink.foundation.design.VisualIdentity
import java.util.Locale

internal enum class SetupStep { USB, PERMISSION, SCREEN, CONFIG, REVIEW, READY }
internal enum class SetupEvent { SUCCESS, FAILURE, RETRY, DETACH }
internal enum class SetupFailure { NO_DEVICE, DENIED, NO_SCREEN, NO_CONFIG, NOT_VERIFIED }
internal data class SetupState(val step: SetupStep = SetupStep.USB, val failure: SetupFailure? = null)
internal data class SetupView(val title: String, val detail: String, val canAdvance: Boolean,
    val canFail: Boolean, val canRetry: Boolean, val realConnection: Boolean = false,
    val profilePersisted: Boolean = false, val settingsApplied: Boolean = false)

// Offline journey only: no callbacks from hardware, no OS permission requests, no persistence.
internal object FirstSetup {
    fun reduce(state: SetupState, event: SetupEvent): SetupState {
        if (event == SetupEvent.DETACH) return SetupState()
        if (state.failure != null) return if (event == SetupEvent.RETRY) SetupState() else state
        if (state.step == SetupStep.READY) return state
        return when (event) {
            SetupEvent.SUCCESS -> SetupState(SetupStep.values()[state.step.ordinal + 1])
            SetupEvent.FAILURE -> state.copy(failure = when (state.step) {
                SetupStep.USB -> SetupFailure.NO_DEVICE
                SetupStep.PERMISSION -> SetupFailure.DENIED
                SetupStep.SCREEN -> SetupFailure.NO_SCREEN
                SetupStep.CONFIG -> SetupFailure.NO_CONFIG
                SetupStep.REVIEW -> SetupFailure.NOT_VERIFIED
                SetupStep.READY -> error("Terminal state")
            })
            SetupEvent.RETRY, SetupEvent.DETACH -> state
        }
    }

    fun present(state: SetupState, locale: Locale): SetupView {
        val ar = VisualIdentity.direction(locale) == VisualIdentity.Direction.RTL
        fun l(en: String, arabic: String) = if (ar) arabic else en
        val title = when (state.step) {
            SetupStep.USB -> l("1. USB discovery", "١. اكتشاف USB")
            SetupStep.PERMISSION -> l("2. USB permission", "٢. إذن USB")
            SetupStep.SCREEN -> l("3. Screen discovery", "٣. اكتشاف الشاشة")
            SetupStep.CONFIG -> l("4. Compatible configuration", "٤. الضبط المتوافق")
            SetupStep.REVIEW -> l("5. Review evidence", "٥. مراجعة الأدلة")
            SetupStep.READY -> l("6. Simulation complete", "٦. اكتملت المحاكاة")
        }
        val detail = when (state.failure) {
            SetupFailure.NO_DEVICE -> l("No simulated USB device.", "لا يوجد جهاز USB محاكى.")
            SetupFailure.DENIED -> l("Simulated USB permission denied. No access granted.", "رفض إذن USB في المحاكاة. لم يُمنح الوصول.")
            SetupFailure.NO_SCREEN -> l("Screen capabilities unknown. Do not guess.", "إمكانيات الشاشة مجهولة. لا تخمين.")
            SetupFailure.NO_CONFIG -> l("No compatible simulated configuration.", "لا يوجد ضبط محاكى متوافق.")
            SetupFailure.NOT_VERIFIED -> l("Evidence missing. Nothing applied.", "الأدلة ناقصة. لم يُطبّق شيء.")
            null -> when (state.step) {
                SetupStep.USB -> l("Simulate detection of one USB device.", "حاكِ اكتشاف جهاز USB واحد.")
                SetupStep.PERMISSION -> l("Simulate only the required USB permission.", "حاكِ إذن USB الضروري فقط.")
                SetupStep.SCREEN -> l("Simulate receipt of screen capabilities.", "حاكِ استلام إمكانيات الشاشة.")
                SetupStep.CONFIG -> l("Simulate a compatible proposal; no real settings.", "حاكِ اقتراحاً متوافقاً؛ لا إعدادات فعلية.")
                SetupStep.REVIEW -> l("Simulate review; no measured or applied values.", "حاكِ المراجعة؛ لا قيم مقاسة أو مطبقة.")
                SetupStep.READY -> l("LAB complete. No profile saved, no vehicle connection.", "اكتمل المختبر. لم يُحفظ ملف شاشة ولم تتصل السيارة.")
            }
        }
        val active = state.failure == null && state.step != SetupStep.READY
        return SetupView(title, detail, active, active, state.failure != null)
    }
}
