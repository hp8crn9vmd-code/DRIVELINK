package com.drivelink.foundation.storage

import java.util.concurrent.CountDownLatch
import java.util.concurrent.ThreadFactory
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import org.junit.Assert.*
import org.junit.Test

class IdleExpirySchedulerTest {
    private class Fixture {
        val workers = mutableListOf<Thread>()
        val scheduler = IdleExpiryScheduler(ThreadFactory { task ->
            Thread(task, "lab-test-expiry").apply { isDaemon = true }.also { workers.add(it) }
        })
        fun awaitStopped() {
            val worker = workers.last()
            worker.join(5000)
            assertFalse("worker did not terminate", worker.isAlive)
        }
    }

    @Test fun cancelledWorkReleasesWorkerAndDoesNotRun() {
        val f = Fixture()
        val calls = AtomicInteger()
        assertTrue(f.workers.isEmpty())
        repeat(100) {
            val ticket = f.scheduler.schedule(60000) { calls.incrementAndGet() }
            repeat(10) { ticket.cancel() }
            f.awaitStopped()
        }
        assertEquals(0, calls.get())
        assertEquals(100, f.workers.size)
        assertTrue(f.workers.none { it.isAlive })
    }

    @Test fun completionAndCallbackFailureReleaseWorker() {
        val f = Fixture()
        val calls = AtomicInteger()
        repeat(100) {
            val done = CountDownLatch(1)
            f.scheduler.schedule(0) { calls.incrementAndGet(); done.countDown() }
            assertTrue(done.await(5, TimeUnit.SECONDS))
            f.awaitStopped()
        }
        val done = CountDownLatch(1)
        f.scheduler.schedule(0) { done.countDown(); error("intentional test failure") }
        assertTrue(done.await(5, TimeUnit.SECONDS))
        f.awaitStopped()
        assertEquals(100, calls.get())
        assertEquals(101, f.workers.size)
        assertTrue(f.workers.none { it.isAlive })
    }

    @Test fun rearmFromCallbackUsesSameWorkerAndExitsAfterReplacement() {
        val f = Fixture()
        repeat(100) {
            val done = CountDownLatch(1)
            f.scheduler.schedule(0) { f.scheduler.schedule(0) { done.countDown() } }
            assertTrue(done.await(5, TimeUnit.SECONDS))
            f.awaitStopped()
        }
        assertEquals(100, f.workers.size)
        assertTrue(f.workers.none { it.isAlive })
    }

    @Test fun queuedWorkIsBoundedAndCancellationCannotInterruptRunningWork() {
        val f = Fixture()
        val started = CountDownLatch(1)
        val release = CountDownLatch(1)
        val ran = AtomicInteger()
        val running = f.scheduler.schedule(0) {
            started.countDown()
            if (release.await(5, TimeUnit.SECONDS)) ran.incrementAndGet()
        }
        try {
            assertTrue(started.await(5, TimeUnit.SECONDS))
            val queued = f.scheduler.schedule(60000) { ran.addAndGet(100) }
            try {
                try {
                    f.scheduler.schedule(60000) { ran.addAndGet(1000) }
                    fail("second queued callback accepted")
                } catch (_: IllegalStateException) { }
            } finally { queued.cancel() }
            running.cancel()
        } finally { release.countDown() }
        f.awaitStopped()
        assertEquals(1, ran.get())
        assertEquals(1, f.workers.size)
    }
}
