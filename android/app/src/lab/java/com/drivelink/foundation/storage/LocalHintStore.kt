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

internal interface HintRecordStorage {
    fun replace(record: ByteArray)
    fun read(): ByteArray
    fun delete()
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
    private val ttlMs: Long = 60_000L
) {
    init { require(ttlMs in 1L..600_000L) }
    private var lastTime = 0L
    private var live: ByteArray? = null
    private fun time(): Long {
        val now = elapsedMs()
        check(now >= lastTime) { "stale clock" }
        lastTime = now
        return now
    }
    private fun digest(bytes: ByteArray) = MessageDigest.getInstance("SHA-256").digest(bytes)

    @Synchronized
    fun save(app: HintApp) {
        live = null
        try {
            val now = time()
            check(now <= Long.MAX_VALUE - ttlMs)
            val record = cipher.encrypt(app, now, now + ttlMs)
            check(record.size == HintCipher.RECORD_BYTES)
            storage.replace(record)
            live = digest(record)
        } catch (failure: Exception) {
            try { storage.delete() } catch (cleanup: Exception) { failure.addSuppressed(cleanup) }
            throw failure
        }
    }

    @Synchronized
    fun consume(): HistoricalHint? {
        val expected = live
        live = null // retire before I/O, time validation or parsing
        var result: HistoricalHint? = null
        try {
            val now = time()
            if (expected != null) {
                val record = storage.read()
                check(record.size == HintCipher.RECORD_BYTES &&
                    MessageDigest.isEqual(expected, digest(record))) { "record unavailable" }
                result = cipher.decrypt(record, now, ttlMs)
            }
        } catch (failure: Exception) {
            try { storage.delete() } catch (cleanup: Exception) { failure.addSuppressed(cleanup) }
            throw failure
        }
        // Deletion must succeed before any hint is returned.
        storage.delete()
        return result
    }

    @Synchronized
    fun clear() {
        live = null
        storage.delete()
    }
}
