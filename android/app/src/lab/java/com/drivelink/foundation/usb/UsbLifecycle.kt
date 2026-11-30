package com.drivelink.foundation.usb

// Pure LAB state reducer. No Android USB APIs or device I/O.
internal enum class UsbPhase { IDLE, DISCOVERED, AUTHORIZED, OPEN, FAULT }
internal enum class UsbResult { ACCEPTED, STALE, INVALID, UNAVAILABLE }
internal data class UsbSnapshot(val generation: Long = 0, val phase: UsbPhase = UsbPhase.IDLE)
internal class UsbLifecycle {
    var snapshot = UsbSnapshot()
        private set

    fun discover(generation: Long, count: Int): UsbResult {
        if (generation <= snapshot.generation) return UsbResult.STALE
        if (count < 0) return UsbResult.INVALID
        if (snapshot.phase != UsbPhase.IDLE) return UsbResult.UNAVAILABLE
        snapshot = UsbSnapshot(generation, if (count == 1) UsbPhase.DISCOVERED else UsbPhase.IDLE)
        return if (count == 1) UsbResult.ACCEPTED else UsbResult.UNAVAILABLE
    }

    fun permission(generation: Long, granted: Boolean): UsbResult =
        transition(generation, UsbPhase.DISCOVERED, if (granted) UsbPhase.AUTHORIZED else UsbPhase.FAULT)

    fun opened(generation: Long, acquired: Boolean): UsbResult =
        transition(generation, UsbPhase.AUTHORIZED, if (acquired) UsbPhase.OPEN else UsbPhase.FAULT)

    fun fault(generation: Long): UsbResult = transition(generation, UsbPhase.OPEN, UsbPhase.FAULT)

    fun detach(generation: Long): UsbResult {
        if (generation <= 0 || generation != snapshot.generation) return UsbResult.STALE
        if (snapshot.phase == UsbPhase.IDLE) return UsbResult.UNAVAILABLE
        snapshot = snapshot.copy(phase = UsbPhase.IDLE)
        return UsbResult.ACCEPTED
    }

    private fun transition(generation: Long, from: UsbPhase, to: UsbPhase): UsbResult {
        if (generation <= 0 || generation != snapshot.generation) return UsbResult.STALE
        if (snapshot.phase != from) return UsbResult.UNAVAILABLE
        snapshot = snapshot.copy(phase = to)
        return UsbResult.ACCEPTED
    }
}
