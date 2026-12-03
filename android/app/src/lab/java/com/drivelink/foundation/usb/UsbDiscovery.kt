package com.drivelink.foundation.usb

// Opaque, session-local fixture identifiers, never serial numbers.
internal enum class UsbMode { ACCESSORY, HOST, UNKNOWN }
internal data class Candidate(val token: Long, val mode: UsbMode)
internal enum class DiscoveryResult { EMPTY, SELECTED, DUPLICATE, AMBIGUOUS, UNSUPPORTED, INVALID, STALE, EXHAUSTED }
internal class UsbDiscovery(private val lifecycle: UsbLifecycle = UsbLifecycle()) {
    private var lastSequence = 0L
    var selected: Candidate? = null
        private set
    val snapshot get() = lifecycle.snapshot

    // Full enumeration snapshots from one ordered owner, not raw broadcast deltas.
    fun scan(sequence: Long, candidates: List<Candidate>): DiscoveryResult {
        if (sequence <= lastSequence) return DiscoveryResult.STALE
        if (sequence == Long.MAX_VALUE) {
            lastSequence = sequence
            clear()
            return DiscoveryResult.EXHAUSTED
        }
        // Empty snapshots still advance sequence and revoke the prior selection.
        if (candidates.isEmpty()) {
            lastSequence = sequence
            clear()
            return DiscoveryResult.EMPTY
        }
        if (!validCandidates(candidates)) {
            lastSequence = sequence
            clear()
            return DiscoveryResult.INVALID
        }
        lastSequence = sequence
        val candidate = candidates.singleOrNull()
        if (candidate != null && candidate == selected) return DiscoveryResult.DUPLICATE
        clear()
        if (candidate == null) return DiscoveryResult.AMBIGUOUS
        if (candidate.mode != UsbMode.ACCESSORY) return DiscoveryResult.UNSUPPORTED
        if (snapshot.generation == Long.MAX_VALUE) return DiscoveryResult.EXHAUSTED
        check(lifecycle.discover(snapshot.generation + 1, 1) == UsbResult.ACCEPTED)
        selected = candidate
        return DiscoveryResult.SELECTED
    }

    // Singleton snapshots need no duplicate-tracking collection.
    private fun validCandidates(candidates: List<Candidate>): Boolean {
        return when (candidates.size) {
            1 -> candidates[0].token > 0
            in 2..64 -> {
                val seen = HashSet<Long>()
                candidates.all { it.token > 0 && seen.add(it.token) }
            }
            else -> false
        }
    }

    // A newer observation with invalid time cannot establish or retain authorization.
    fun invalidate(sequence: Long): DiscoveryResult {
        if (sequence <= lastSequence) return DiscoveryResult.STALE
        lastSequence = sequence
        clear()
        return if (sequence == Long.MAX_VALUE) DiscoveryResult.EXHAUSTED else DiscoveryResult.INVALID
    }

    fun restart(old: Long,next: Long): UsbResult {
        if (selected==null || snapshot.generation!=old || next<=old || snapshot.phase!=UsbPhase.FAULT) return UsbResult.INVALID
        check(lifecycle.detach(old)==UsbResult.ACCEPTED)
        return lifecycle.discover(next,1)
    }

    private fun clear() {
        if (selected != null) {
            check(lifecycle.detach(snapshot.generation) == UsbResult.ACCEPTED)
            selected = null
        }
    }
}
