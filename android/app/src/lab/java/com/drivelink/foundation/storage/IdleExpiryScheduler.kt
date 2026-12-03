package com.drivelink.foundation.storage

import java.util.concurrent.ScheduledFuture
import java.util.concurrent.ScheduledThreadPoolExecutor
import java.util.concurrent.ThreadFactory
import java.util.concurrent.TimeUnit

// Process-local scheduler: no idle worker after the last queued/running task.
// Callbacks run outside the monitor so they can rearm or cancel without lock inversion.
internal class IdleExpiryScheduler(private val threads: ThreadFactory = ThreadFactory { action ->
    Thread(action, "drivelink-lab-expiry").apply { isDaemon = true }
}) : ExpiryScheduler {
    private class Pool(val executor: ScheduledThreadPoolExecutor) {
        var outstanding = 0
        var queued = 0
    }
    private enum class State { QUEUED, RUNNING, DONE }
    private class Work(val pool: Pool) {
        var state = State.QUEUED
        var future: ScheduledFuture<*>? = null
    }
    private var pool: Pool? = null

    @Synchronized
    override fun schedule(delayMs: Long, action: () -> Unit): ExpiryTicket {
        require(delayMs >= 0)
        val current = pool ?: Pool(ScheduledThreadPoolExecutor(1, threads).apply {
            removeOnCancelPolicy = true
        }).also { pool = it }
        // The owner has one pending expiry; a running callback may rearm it.
        check(current.queued == 0)
        val work = Work(current)
        current.outstanding++
        current.queued++
        try {
            work.future = current.executor.schedule({ execute(work, action) }, delayMs, TimeUnit.MILLISECONDS)
        } catch (failure: Exception) {
            current.queued--
            release(work)
            throw failure
        }
        return ExpiryTicket { cancel(work) }
    }

    private fun execute(work: Work, action: () -> Unit) {
        synchronized(this) {
            if (work.state != State.QUEUED) return
            work.state = State.RUNNING
            work.pool.queued--
        }
        try { action() } finally { synchronized(this) { release(work) } }
    }

    @Synchronized
    private fun cancel(work: Work) {
        // Running work finishes without interruption; LocalHintStore checks identity.
        if (work.state != State.QUEUED) return
        work.pool.queued--
        work.future?.cancel(false)
        release(work)
    }

    // Called only under the monitor. Shutdown never waits on the worker.
    private fun release(work: Work) {
        work.state = State.DONE
        work.future = null
        val current = work.pool
        current.outstanding--
        if (current.outstanding == 0) {
            check(pool === current)
            pool = null
            current.executor.shutdown()
        }
    }
}
