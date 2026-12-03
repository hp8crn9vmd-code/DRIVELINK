package com.drivelink.foundation.storage

import java.lang.management.ManagementFactory
import com.sun.management.ThreadMXBean
import javax.crypto.spec.SecretKeySpec

private class Memory: HintRecordStorage {
    var bytes: ByteArray? = null
    var deletes = 0
    override fun replace(record: ByteArray) { bytes = record.copyOf() }
    override fun read() = checkNotNull(bytes).copyOf()
    override fun delete() { deletes++; bytes = null }
}
private class Timer: ExpiryScheduler {
    class Task(val delay: Long, val action: () -> Unit) { var cancelled = false }
    val tasks = mutableListOf<Task>()
    override fun schedule(delayMs: Long, action: () -> Unit): ExpiryTicket {
        val t = Task(delayMs, action)
        tasks.add(t)
        return ExpiryTicket { t.cancelled = true }
    }
}
fun main(args: Array<String>) {
    val fixed = args.single() == "fixed"
    val bean = ManagementFactory.getThreadMXBean() as ThreadMXBean
    check(bean.isThreadAllocatedMemorySupported && bean.isCurrentThreadCpuTimeSupported)
    bean.isThreadAllocatedMemoryEnabled = true
    bean.isThreadCpuTimeEnabled = true
    val tid = Thread.currentThread().id
    val key = SecretKeySpec(ByteArray(32) { 7 }, "AES")
    repeat(10) { round ->
        var now = 10L
        var reads = 0
        val disk = Memory()
        val timer = Timer()
        val store = LocalHintStore(disk, HintCipher { key }, { reads++; now }, 100, timer)
        store.save(HintApp.MAPS)
        val original = timer.tasks.single()
        now = 40
        original.action()
        check(timer.tasks.size == 2)
        val initialReads = reads
        val startBytes = bean.getThreadAllocatedBytes(tid)
        val startCpu = bean.currentThreadCpuTime
        repeat(10000) { original.action() }
        val cpu = bean.currentThreadCpuTime - startCpu
        val allocated = bean.getThreadAllocatedBytes(tid) - startBytes
        val scheduled = timer.tasks.size
        val active = timer.tasks.count { !it.cancelled }
        val readDelta = reads - initialReads
        check(scheduled == if (fixed) 2 else 10002)
        check(active == if (fixed) 1 else 10002)
        check(readDelta == if (fixed) 0 else 10000)
        check(disk.bytes != null && disk.deletes == 0)
        now = 110
        if (fixed) { original.action(); check(disk.bytes != null) }
        timer.tasks.last().action()
        check(disk.bytes == null && disk.deletes == 1)
        repeat(10000) { original.action() }
        check(timer.tasks.size == scheduled && disk.deletes == 1)
        check(store.consume() == null)
        if (round >= 5) println("$round,$scheduled,$active,$readDelta,$cpu,$allocated")
    }
}
