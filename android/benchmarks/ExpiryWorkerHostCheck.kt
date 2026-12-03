package com.drivelink.foundation.storage
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.ThreadFactory
import java.util.concurrent.atomic.AtomicInteger
fun main() {
    val workers = mutableListOf<Thread>()
    val scheduler = IdleExpiryScheduler(ThreadFactory { task -> Thread(task, "test-expiry").also { workers.add(it) } })
    fun stopped() { workers.last().join(5000); check(!workers.last().isAlive) }
    check(workers.isEmpty())
    val executed = AtomicInteger()
    repeat(100) {
        val ticket = scheduler.schedule(60000) { executed.incrementAndGet() }
        repeat(10) { ticket.cancel() }
        stopped()
    }
    check(executed.get() == 0)
    repeat(100) {
        val done = CountDownLatch(1)
        scheduler.schedule(0) { executed.incrementAndGet(); done.countDown() }
        check(done.await(5, TimeUnit.SECONDS)); stopped()
    }
    check(executed.get() == 100)
    repeat(100) {
        val done = CountDownLatch(1)
        scheduler.schedule(0) { scheduler.schedule(0) { done.countDown() } }
        check(done.await(5, TimeUnit.SECONDS)); stopped()
    }
    check(workers.size == 300)
    check(workers.none { it.isAlive })
    val done = CountDownLatch(1)
    scheduler.schedule(0) { done.countDown(); error("intentional failure") }
    check(done.await(5, TimeUnit.SECONDS)); stopped()
    check(workers.none { it.isAlive })
    println("PASS cancellation=100 completion=100 rearm=100 failure=1; created=${workers.size}; alive=${workers.count { it.isAlive }}; cancelled callbacks executed=0")
}
