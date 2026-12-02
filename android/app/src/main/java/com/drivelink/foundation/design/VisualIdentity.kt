package com.drivelink.foundation.design

import java.util.Locale
import kotlin.math.pow

/** Offline design contract. No Android or vehicle dependencies. */
object VisualIdentity {
    enum class Direction { LTR, RTL }
    enum class LogicalEdge { START, END }
    enum class PhysicalEdge { LEFT, RIGHT }
    enum class Icon { BACK, FORWARD, PHONE, MAP, USB, PLAY, MICROPHONE, SETTINGS }
    enum class Status { CONNECTED, DISCONNECTED, UNKNOWN, WARNING, UNSUPPORTED }

    data class Palette(
        val background: Int, val surface: Int, val text: Int, val muted: Int,
        val accent: Int, val onAccent: Int, val success: Int, val warning: Int,
        val error: Int, val outline: Int
    )
    val dark = Palette(0x101820, 0x1B2833, 0xF4F7FA, 0xBAC8D3,
        0x57D6C5, 0x10241F, 0x80E1A0, 0xFFD17A, 0xFFB4AB, 0x879BAA)
    val light = Palette(0xF5F8FA, 0xFFFFFF, 0x182630, 0x435967,
        0x006B60, 0xFFFFFF, 0x146A38, 0x805000, 0xA52B29, 0x647987)

    const val minTouchDp = 48
    const val roadTouchDp = 64
    const val bodySp = 16
    const val titleSp = 24
    const val statusSp = 14
    val spacingDp: List<Int> get() = listOf(4, 8, 12, 16, 24, 32)

    fun direction(locale: Locale): Direction =
        if (locale.language == "ar") Direction.RTL else Direction.LTR

    fun edge(edge: LogicalEdge, direction: Direction): PhysicalEdge =
        if ((edge == LogicalEdge.START) == (direction == Direction.LTR))
            PhysicalEdge.LEFT else PhysicalEdge.RIGHT

    fun mirror(icon: Icon, direction: Direction): Boolean =
        direction == Direction.RTL && (icon == Icon.BACK || icon == Icon.FORWARD)

    /** Explicit text; color never supplies the sole status signal. */
    fun statusLabel(status: Status, locale: Locale): String {
        val arabic = direction(locale) == Direction.RTL
        return when (status) {
            Status.CONNECTED -> if (arabic) "متصل" else "Connected"
            Status.DISCONNECTED -> if (arabic) "غير متصل" else "Disconnected"
            Status.UNKNOWN -> if (arabic) "غير معروف" else "Unknown"
            Status.WARNING -> if (arabic) "تحذير" else "Warning"
            Status.UNSUPPORTED -> if (arabic) "غير مدعوم" else "Unsupported"
        }
    }

    /** sRGB relative luminance contrast; inputs are 24-bit RGB. */
    fun contrast(first: Int, second: Int): Double {
        fun luminance(rgb: Int): Double {
            require(rgb in 0..0xFFFFFF)
            fun channel(shift: Int): Double {
                val c = ((rgb shr shift) and 255) / 255.0
                return if (c <= 0.04045) c / 12.92 else ((c + 0.055) / 1.055).pow(2.4)
            }
            return 0.2126 * channel(16) + 0.7152 * channel(8) + 0.0722 * channel(0)
        }
        val a = luminance(first)
        val b = luminance(second)
        return (maxOf(a, b) + 0.05) / (minOf(a, b) + 0.05)
    }
}
