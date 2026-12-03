package com.drivelink.foundation.storage

import javax.crypto.spec.SecretKeySpec
import org.junit.Assert.*
import org.junit.Test

class LocalHintStoreTest {
    private class Memory : HintRecordStorage {
        var bytes: ByteArray? = null
        var deleteFails = false
        var writeFails = false
        override fun replace(record: ByteArray) {
            if (writeFails) error("write")
            bytes = record.copyOf()
        }
        override fun read() = bytes!!.copyOf()
        override fun delete() {
            if (deleteFails) error("delete")
            bytes = null
        }
    }
    private class ManualScheduler : ExpiryScheduler {
        class Task(val delay: Long, val action: () -> Unit) {
            var cancelled = false
        }
        val tasks = mutableListOf<Task>()
        var reject = false
        override fun schedule(delayMs: Long, action: () -> Unit): ExpiryTicket {
            if (reject) error("schedule")
            val task = Task(delayMs, action)
            tasks += task
            return ExpiryTicket { task.cancelled = true }
        }
    }
    private class Fixture {
        val disk = Memory()
        var now = 10L
        val cipher = HintCipher { SecretKeySpec(ByteArray(32) { 7 }, "AES") }
        fun owner(scheduler: ExpiryScheduler? = null) =
            LocalHintStore(disk, cipher, { now }, 100, scheduler)
        val store = owner()
    }
    private fun rejects(block: () -> Unit) {
        try { block(); fail("expected rejection") } catch (_: Exception) { }
    }

    @Test fun roundTripAllAppsOneUse() {
        val f = Fixture()
        for (app in HintApp.values()) {
            f.store.save(app)
            assertEquals(HintCipher.RECORD_BYTES, f.disk.bytes!!.size)
            val hint = f.store.consume()!!
            assertEquals(app, hint.app)
            assertFalse(hint.resumeAuthorized)
            assertNull(f.disk.bytes)
            assertNull(f.store.consume())
        }
    }
    @Test fun encryptionUsesFreshIvAndAuthenticates() {
        val f = Fixture()
        val a = f.cipher.encrypt(HintApp.MAPS, 10, 110)
        val b = f.cipher.encrypt(HintApp.MAPS, 10, 110)
        assertFalse(a.contentEquals(b))
        for (index in a.indices) {
            val changed = a.copyOf()
            changed[index] = (changed[index].toInt() xor 1).toByte()
            rejects { f.cipher.decrypt(changed, 10, 100) }
        }
        val other = HintCipher { SecretKeySpec(ByteArray(32) { 8 }, "AES") }
        rejects { other.decrypt(a, 10, 100) }
    }
    @Test fun expiryBoundary() {
        val f = Fixture()
        f.store.save(HintApp.PHONE)
        f.now = 109
        assertNotNull(f.store.consume())
        f.store.save(HintApp.PHONE)
        f.now = 209
        rejects { f.store.consume() }
        assertNull(f.disk.bytes)
        assertNull(f.store.consume())
    }
    @Test fun oldCopyCannotReplaceNew() {
        val f = Fixture()
        f.store.save(HintApp.PHONE)
        val old = f.disk.bytes!!.copyOf()
        f.store.save(HintApp.MAPS)
        f.disk.bytes = old
        rejects { f.store.consume() }
        assertNull(f.disk.bytes)
        assertNull(f.store.consume())
    }
    @Test fun newOwnerRejectsRestoredBackup() {
        val f = Fixture()
        f.store.save(HintApp.YOUTUBE)
        assertNull(f.owner().consume())
        assertNull(f.disk.bytes)
    }
    @Test fun corruptionAndOversizeAreRetired() {
        val f = Fixture()
        for (size in listOf(0, 45, 47, 4096)) {
            f.store.save(HintApp.WHATSAPP)
            f.disk.bytes = ByteArray(size)
            rejects { f.store.consume() }
            assertNull(f.disk.bytes)
        }
    }
    @Test fun deletionFailureDoesNotReturnHintOrReviveIt() {
        val f = Fixture()
        f.store.save(HintApp.PHONE)
        f.disk.deleteFails = true
        rejects { f.store.consume() }
        f.disk.deleteFails = false
        assertNull(f.store.consume())
        assertNull(f.disk.bytes)
    }
    @Test fun writeFailureAndClockRollbackRetirePriorRecord() {
        val f = Fixture()
        f.store.save(HintApp.MAPS)
        f.disk.writeFails = true
        rejects { f.store.save(HintApp.PHONE) }
        f.disk.writeFails = false
        assertNull(f.store.consume())
        f.store.save(HintApp.ASSISTANT)
        f.now = 9
        rejects { f.store.consume() }
        f.now = 10
        assertNull(f.store.consume())
    }
    @Test fun clearAndOverflowFailClosed() {
        val f = Fixture()
        f.store.save(HintApp.PHONE)
        f.store.clear()
        assertNull(f.store.consume())
        f.now = Long.MAX_VALUE
        rejects { f.store.save(HintApp.PHONE) }
        assertNull(f.store.consume())
    }

    @Test fun scheduledDeletionAtDeadline() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        store.save(HintApp.PHONE)
        assertEquals(100L, timer.tasks.single().delay)
        f.now = 110
        timer.tasks.single().action()
        assertNull(f.disk.bytes)
        assertFalse(store.cleanupPending())
        assertNull(store.consume())
    }
    @Test fun earlyTimerReschedulesWithoutDeleting() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        store.save(HintApp.MAPS)
        f.now = 40
        timer.tasks.single().action()
        assertNotNull(f.disk.bytes)
        assertEquals(70L, timer.tasks.last().delay)
        f.now = 110
        timer.tasks.last().action()
        assertNull(f.disk.bytes)
    }
    @Test fun staleTimerCannotDeleteReplacementOrReviveClearedRecord() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        store.save(HintApp.PHONE)
        val old = timer.tasks.single()
        f.now = 20
        store.save(HintApp.MAPS)
        assertTrue(old.cancelled)
        f.now = 110
        old.action()
        assertNotNull(f.disk.bytes)
        assertEquals(HintApp.MAPS, store.consume()!!.app)
        assertTrue(timer.tasks.last().cancelled)
        timer.tasks.last().action()
        assertNull(f.disk.bytes)
    }
    @Test fun failedScheduledDeletionIsObservableAndRetried() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        store.save(HintApp.PHONE)
        f.disk.deleteFails = true
        f.now = 110
        timer.tasks.single().action()
        assertTrue(store.cleanupPending())
        assertNotNull(f.disk.bytes)
        rejects { store.purgeExpired() }
        f.disk.deleteFails = false
        assertTrue(store.purgeExpired())
        assertFalse(store.cleanupPending())
        assertNull(store.consume())
    }
    @Test fun schedulingFailureAndClockRollbackFailClosed() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        timer.reject = true
        rejects { store.save(HintApp.MAPS) }
        assertNull(f.disk.bytes)
        timer.reject = false
        store.save(HintApp.PHONE)
        f.now = 9
        timer.tasks.single().action()
        assertTrue(store.cleanupPending())
        f.now = 10
        assertTrue(store.purgeExpired())
        assertNull(store.consume())
    }
    @Test fun explicitPurgeRespectsTtlAndCancelsTimer() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        store.save(HintApp.PHONE)
        f.now = 109
        assertFalse(store.purgeExpired())
        f.now = 110
        assertTrue(store.purgeExpired())
        assertTrue(timer.tasks.single().cancelled)
        assertNull(f.disk.bytes)
        assertFalse(store.purgeExpired())
    }

    @Test fun repeatedEarlyCallbackCannotMultiplyScheduledWork() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        store.save(HintApp.MAPS)
        val original = timer.tasks.single()
        f.now = 40
        original.action()
        assertTrue(original.cancelled)
        assertEquals(2,timer.tasks.size)
        val replacement = timer.tasks.last()
        assertEquals(70L,replacement.delay)
        repeat(10000) { original.action() }
        assertEquals(2,timer.tasks.size)
        assertEquals(1,timer.tasks.count { !it.cancelled })
        assertNotNull(f.disk.bytes)
        f.now = 110
        original.action()
        assertNotNull(f.disk.bytes)
        replacement.action()
        assertNull(f.disk.bytes)
        assertTrue(replacement.cancelled)
        repeat(10000) { replacement.action() }
        assertEquals(2,timer.tasks.size)
        assertFalse(store.cleanupPending())
        assertNull(store.consume())
    }

    @Test fun earlyRescheduleFailureRetiresTimerAndAuthority() {
        val f = Fixture()
        val timer = ManualScheduler()
        val store = f.owner(timer)
        store.save(HintApp.PHONE)
        val original = timer.tasks.single()
        timer.reject = true
        f.now = 40
        original.action()
        assertTrue(original.cancelled)
        assertTrue(store.cleanupPending())
        repeat(1000) { original.action() }
        assertEquals(1,timer.tasks.size)
        assertTrue(store.purgeExpired())
        assertNull(f.disk.bytes)
        assertNull(store.consume())
    }
    @Test fun replacementAndForeignRecordTokensCannotConsumeOrClearCurrentRecord() {
        val f=Fixture()
        val first=f.store.save(HintApp.PHONE)
        val current=f.store.save(HintApp.MAPS)
        val bytes=f.disk.bytes!!.copyOf()
        for (token in listOf(first,HintRecordToken())) {
            assertNull(f.store.consumeOwned(token))
            assertFalse(f.store.clearOwned(token))
            assertArrayEquals(bytes,f.disk.bytes)
        }
        assertFalse(f.store.clearOwned(null))
        assertArrayEquals(bytes,f.disk.bytes)
        assertEquals(HintApp.MAPS,f.store.consumeOwned(current)!!.app)
        assertNull(f.disk.bytes)
        assertNull(f.store.consumeOwned(current))
        assertTrue(f.store.clearOwned(current))
    }

    @Test fun ownedCleanupRetriesDeletionFailureWithoutReturningHint() {
        val f=Fixture()
        val token=f.store.save(HintApp.ASSISTANT)
        f.disk.deleteFails=true
        rejects { f.store.consumeOwned(token) }
        assertTrue(f.store.cleanupPending())
        f.disk.deleteFails=false
        assertNull(f.store.consumeOwned(token))
        assertTrue(f.store.clearOwned(null))
        assertFalse(f.store.cleanupPending())
        assertNull(f.disk.bytes)
    }
}
