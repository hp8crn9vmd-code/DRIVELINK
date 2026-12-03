package com.drivelink.foundation.usb

import java.lang.management.ManagementFactory
import com.sun.management.ThreadMXBean

// Host JVM only. Identical workload for old and current FIFO source blobs.
fun main(args: Array<String>) {
    val variant = args.single()
    require(variant == "baseline" || variant == "current")
    val bean = ManagementFactory.getThreadMXBean() as ThreadMXBean
    check(bean.isThreadAllocatedMemorySupported && bean.isCurrentThreadCpuTimeSupported)
    bean.isThreadAllocatedMemoryEnabled = true
    bean.isThreadCpuTimeEnabled = true
    val tid = Thread.currentThread().id
    val capacity = 65536
    val cycles = 10000
    val src = ByteArray(4096) { (it * 31 + 7).toByte() }
    val dst = ByteArray(4096)
    val field = UsbTransport::class.java.getDeclaredField(if (variant == "baseline") "buffer" else "payload")
    field.isAccessible = true
    for (round in 0 until 5) {
        val q = UsbTransport(capacity)
        fun retained() = (field.get(q) as ByteArray?)?.size ?: 0
        var maxPayload = retained()
        var transferred = 0L
        var idle = 0
        val cpuStart = bean.currentThreadCpuTime
        val bytesStart = bean.getThreadAllocatedBytes(tid)
        val wallStart = System.nanoTime()
        for (i in 1..cycles) {
            val g = i.toLong()
            check(q.start(g) == TransferStatus.OK)
            check(q.queued == 0)
            if (i % 4 == 0) {
                // Repeated split drains and wrapped writes at 4096-byte occupancy.
                check(q.offer(g, src, 0, src.size) == Transfer(TransferStatus.OK, src.size))
                maxPayload = maxOf(maxPayload, retained())
                check(q.drain(g, dst, 0, 1024) == Transfer(TransferStatus.OK, 1024))
                for (j in 0 until 1024) check(dst[j] == src[j])
                check(q.offer(g, src, 0, 1024) == Transfer(TransferStatus.OK, 1024))
                check(q.drain(g, dst, 0, dst.size) == Transfer(TransferStatus.OK, dst.size))
                for (j in dst.indices) check(dst[j] == src[(j + 1024) % src.size])
                transferred += 5120
            } else {
                idle++
                check(q.offer(g, src, 0, 0) == Transfer(TransferStatus.OK))
                check(q.drain(g, dst, 0, 1) == Transfer(TransferStatus.EMPTY))
            }
            check(q.offer(g - 1, src, 0, 1).status == TransferStatus.STALE)
            check(q.close(g) == TransferStatus.OK && q.queued == 0)
            check(retained() == if (variant == "baseline") capacity else 0)
        }
        val wall = System.nanoTime() - wallStart
        val allocated = bean.getThreadAllocatedBytes(tid) - bytesStart
        val cpu = bean.currentThreadCpuTime - cpuStart
        check(transferred == 12800000L && idle == 7500)
        if (round >= 2) println("$variant,$round,$cycles,$idle,$transferred,$maxPayload,${retained()},$cpu,$wall,$allocated")
    }
}
