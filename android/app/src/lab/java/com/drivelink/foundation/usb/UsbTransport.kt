package com.drivelink.foundation.usb

internal enum class TransferStatus { OK, STALE, INVALID, FULL, EMPTY, CLOSED }
internal data class Transfer(val status: TransferStatus, val count: Int = 0) {
    companion object {
        // Immutable status/count values, never session authority or payload.
        private val emptyResults = TransferStatus.values().map { Transfer(it) }.toTypedArray()
        fun empty(status: TransferStatus): Transfer = emptyResults[status.ordinal]
    }
}

// Single-owner, bounded byte FIFO. No USB I/O or protocol framing.
internal class UsbTransport(private val capacity: Int = 65536) {
    init { require(capacity in 1..1048576) }
    // Allocate only for accepted non-empty data. Grow geometrically within the configured bound.
    private var payload: ByteArray? = null
    private var head = 0
    private var size = 0
    private var generation = 0L
    private var active = false
    val queued get() = size
    // Exact retained byte-array payload, not JVM/Android heap or RSS.
    val retainedPayloadBytes get() = payload?.size ?: 0
    fun start(g: Long): TransferStatus {
        if (g <= generation) return TransferStatus.STALE
        if (active) return TransferStatus.INVALID
        generation = g; active = true
        return TransferStatus.OK
    }
    fun close(g: Long): TransferStatus {
        if (g != generation || g <= 0) return TransferStatus.STALE
        if (!active) return TransferStatus.CLOSED
        payload?.fill(0)
        payload = null
        head = 0; size = 0; active = false
        return TransferStatus.OK
    }
    private fun validate(g: Long, bytes: ByteArray, offset: Int, length: Int): TransferStatus {
        if (g != generation || g <= 0) return TransferStatus.STALE
        if (!active) return TransferStatus.CLOSED
        if (offset < 0 || length < 0 || offset > bytes.size || length > bytes.size-offset) return TransferStatus.INVALID
        return TransferStatus.OK
    }
    // Called only after generation, range and total occupancy validation.
    private fun ensurePayload(required: Int): ByteArray {
        val old = payload
        if (old != null && required <= old.size) return old
        // A 1 KiB initial floor avoids repeated small growth; double only on demand.
        // Capacity <= 1 MiB, so doubling cannot overflow Int.
        val target = minOf(capacity, maxOf(required, if (old == null) 1024 else old.size * 2))
        val next = ByteArray(target)
        if (old != null) {
            val first = minOf(size, old.size - head)
            old.copyInto(next, 0, head, head + first)
            if (first < size) old.copyInto(next, first, 0, size - first)
            old.fill(0)
        }
        head = 0
        payload = next
        return next
    }
    fun offer(g: Long, src: ByteArray, offset: Int, length: Int): Transfer {
        val status = validate(g,src,offset,length)
        if (status != TransferStatus.OK) return Transfer.empty(status)
        if (length > capacity-size) return Transfer.empty(TransferStatus.FULL)
        if (length == 0) return Transfer.empty(TransferStatus.OK)
        val buffer = ensurePayload(size + length)
        val tail = (head+size)%buffer.size
        val first = minOf(length,buffer.size-tail)
        src.copyInto(buffer,tail,offset,offset+first)
        if (first<length) src.copyInto(buffer,0,offset+first,offset+length)
        size += length
        return Transfer(TransferStatus.OK,length)
    }
    fun drain(g: Long, dst: ByteArray, offset: Int, length: Int): Transfer {
        val status = validate(g,dst,offset,length)
        if (status != TransferStatus.OK) return Transfer.empty(status)
        if (length == 0) return Transfer.empty(TransferStatus.OK)
        if (size == 0) return Transfer.empty(TransferStatus.EMPTY)
        val buffer = checkNotNull(payload)
        val count = minOf(length,size)
        val first = minOf(count,buffer.size-head)
        buffer.copyInto(dst,offset,head,head+first)
        if (first<count) buffer.copyInto(dst,offset+first,0,count-first)
        buffer.fill(0,head,head+first)
        if (first<count) buffer.fill(0,0,count-first)
        head = (head+count)%buffer.size; size -= count
        return Transfer(TransferStatus.OK,count)
    }
}
