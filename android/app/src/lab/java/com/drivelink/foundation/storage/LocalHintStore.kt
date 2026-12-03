package com.drivelink.foundation.storage

import java.nio.ByteBuffer
import java.security.MessageDigest
import javax.crypto.Cipher
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

// Historical LAB hint only: no identifier, content, destination, permission or launch authority.
internal enum class HintApp(val wire: Byte) {
    PHONE(1), WHATSAPP(2), YOUTUBE(3), MAPS(4), ASSISTANT(5)
}

internal data class HistoricalHint(val app: HintApp) {
    val resumeAuthorized: Boolean get() = false
}

// In-memory record identity only. Contains no app, bytes or authority;
// comparison is referential, never a reconstructed or serialized value.
internal class HintRecordToken

internal interface HintRecordStorage {
    fun replace(record: ByteArray)
    fun read(): ByteArray
    fun delete()
}

// Scheduler must defer callbacks and cancel without throwing; stale callbacks
// can still arrive and are checked against the exact in-memory record owner.
internal fun interface ExpiryTicket { fun cancel() }
internal fun interface ExpiryScheduler {
    fun schedule(delayMs: Long, action: () -> Unit): ExpiryTicket
}

internal class HintCipher(private val key: () -> SecretKey) {
    companion object {
        const val RECORD_BYTES = 46
        private const val VERSION: Byte = 1
        private val DOMAIN = "DRIVELINK/LAB/session-hint/v1".toByteArray(Charsets.UTF_8)
    }

    fun encrypt(app: HintApp, saved: Long, expiry: Long): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        // Provider-generated fresh IV; Android Keystore requires randomized encryption.
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val iv = cipher.iv
        check(iv.size == 12)
        cipher.updateAAD(DOMAIN)
        val payload = ByteBuffer.allocate(17).put(app.wire).putLong(saved).putLong(expiry).array()
        val sealed = cipher.doFinal(payload)
        return byteArrayOf(VERSION) + iv + sealed
    }

    fun decrypt(record: ByteArray, now: Long, ttlMs: Long): HistoricalHint {
        require(record.size == RECORD_BYTES && record[0] == VERSION)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, record.copyOfRange(1, 13)))
        cipher.updateAAD(DOMAIN)
        val payload = ByteBuffer.wrap(cipher.doFinal(record, 13, record.size - 13))
        val wire = payload.get()
        val saved = payload.long
        val expiry = payload.long
        require(saved >= 0 && saved <= now && now < expiry && expiry - saved == ttlMs)
        require(!payload.hasRemaining())
        return HistoricalHint(HintApp.values().single { it.wire == wire })
    }
}

/**
 * Single process owner, serialized calls, monotonic clock, one-use live digest.
 * A new owner cannot authorize a record from a former process or backup.
 * No disk read can establish application authority. Failure is explicit.
 */
internal class LocalHintStore(
    private val storage: HintRecordStorage,
    private val cipher: HintCipher,
    private val elapsedMs: () -> Long,
    private val ttlMs: Long = 60_000L,
    private val scheduler: ExpiryScheduler? = null
) {
    init { require(ttlMs in 1L..600_000L) }
    private var lastTime = 0L
    private class LiveRecord(val digest: ByteArray, val expiresAt: Long,
        val token: HintRecordToken = HintRecordToken())
    private var live: LiveRecord? = null
    private var expiryTicket: ExpiryTicket? = null
    // Distinguish callbacks for the same record after an early reschedule.
    private var expiryOwner: Any? = null
    private var deletionPending = false

    @Synchronized
    fun cleanupPending(): Boolean = deletionPending

    private fun retire() {
        live = null
        cancelExpiry()
    }

    private fun cancelExpiry() {
        expiryOwner = null
        expiryTicket?.cancel()
        expiryTicket = null
    }

    private fun deleteRecord() {
        deletionPending = true
        storage.delete()
        deletionPending = false
    }

    private fun cleanupAfter(failure: Exception) {
        retire()
        try { deleteRecord() } catch (cleanup: Exception) {
            if (cleanup !== failure) failure.addSuppressed(cleanup)
        }
    }

    private fun schedule(record: LiveRecord, now: Long) {
        val timer = scheduler ?: return
        cancelExpiry()
        val owner = Any()
        expiryOwner = owner
        expiryTicket = timer.schedule(record.expiresAt - now) { expire(record, owner) }
    }

    @Synchronized
    private fun expire(record: LiveRecord, owner: Any) {
        if (live !== record || expiryOwner !== owner) return
        try {
            val now = time()
            if (now < record.expiresAt) {
                schedule(record, now)
                return
            }
            retire()
            deleteRecord()
        } catch (failure: Exception) {
            // Never return a hint following asynchronous cleanup failure.
            // Report pending deletion; retry on explicit purge/clear/consume.
            retire()
            deletionPending = true
        }
    }

    /** Call after wake/resume or to retry a failed scheduled deletion. */
    @Synchronized
    fun purgeExpired(): Boolean {
        val now = try { time() } catch (failure: Exception) {
            cleanupAfter(failure)
            throw failure
        }
        val record = live
        if (record != null && now < record.expiresAt) return false
        if (record == null && !deletionPending) return false
        retire()
        deleteRecord()
        return true
    }
    private fun time(): Long {
        val now = elapsedMs()
        check(now >= lastTime) { "stale clock" }
        lastTime = now
        return now
    }
    private fun digest(bytes: ByteArray) = MessageDigest.getInstance("SHA-256").digest(bytes)

    @Synchronized
    fun save(app: HintApp): HintRecordToken {
        retire()
        try {
            val now = time()
            check(now <= Long.MAX_VALUE - ttlMs)
            val record = cipher.encrypt(app, now, now + ttlMs)
            check(record.size == HintCipher.RECORD_BYTES)
            storage.replace(record)
            deletionPending = false
            val current = LiveRecord(digest(record), now + ttlMs)
            live = current
            schedule(current, now)
            return current.token
        } catch (failure: Exception) {
            cleanupAfter(failure)
            throw failure
        }
    }

    // A retired or foreign route cannot consume a replacement record.
    // The guard and consumption share the same monitor.
    @Synchronized
    fun consumeOwned(token: HintRecordToken): HistoricalHint? {
        if (live?.token !== token) return null
        return consume()
    }

    // Scope-local cleanup must not delete another live record. With no live
    // record, retry any orphan/pending deletion as before.
    @Synchronized
    fun clearOwned(token: HintRecordToken?): Boolean {
        val current = live
        if (current != null && current.token !== token) return false
        clear()
        return true
    }

    @Synchronized
    fun consume(): HistoricalHint? {
        val expected = live
        retire() // retire before I/O, time validation or parsing
        var result: HistoricalHint? = null
        try {
            val now = time()
            if (expected != null) {
                val record = storage.read()
                check(record.size == HintCipher.RECORD_BYTES &&
                    MessageDigest.isEqual(expected.digest, digest(record))) { "record unavailable" }
                result = cipher.decrypt(record, now, ttlMs)
            }
        } catch (failure: Exception) {
            cleanupAfter(failure)
            throw failure
        }
        // Deletion must succeed before any hint is returned.
        deleteRecord()
        return result
    }

    @Synchronized
    fun clear() {
        retire()
        deleteRecord()
    }
}
