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
    private class Fixture {
        val disk = Memory()
        var now = 10L
        val cipher = HintCipher { SecretKeySpec(ByteArray(32) { 7 }, "AES") }
        fun owner() = LocalHintStore(disk, cipher, { now }, 100)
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
}
