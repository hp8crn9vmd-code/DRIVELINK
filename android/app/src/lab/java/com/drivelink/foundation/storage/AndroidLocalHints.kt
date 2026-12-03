package com.drivelink.foundation.storage

import android.content.Context
import android.os.SystemClock
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import java.io.File
import java.security.KeyStore
import java.security.MessageDigest
import java.util.concurrent.ScheduledThreadPoolExecutor
import java.util.concurrent.TimeUnit
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

// Private app directory, fixed filename, bounded read. Single in-process owner only.
private class AndroidHintRecord(file: File) : HintRecordStorage {
    private val atomic = AtomicFile(file)
    override fun replace(record: ByteArray) {
        require(record.size == HintCipher.RECORD_BYTES)
        val stream = atomic.startWrite()
        try {
            stream.write(record)
            atomic.finishWrite(stream)
        } catch (failure: Exception) {
            atomic.failWrite(stream)
            throw failure
        }
        // AtomicFile.finishWrite can log failures; verify current visible bytes.
        check(MessageDigest.isEqual(record, read())) { "record commit unavailable" }
    }
    override fun read(): ByteArray {
        return atomic.openRead().use { input ->
            val bytes = ByteArray(HintCipher.RECORD_BYTES)
            var offset = 0
            while (offset < bytes.size) {
                val count = input.read(bytes, offset, bytes.size - offset)
                check(count > 0) { "short record" }
                offset += count
            }
            check(input.read() == -1) { "oversized record" }
            bytes
        }
    }
    override fun delete() {
        atomic.delete()
        val base = atomic.baseFile
        check(listOf(base, File(base.path + ".bak"), File(base.path + ".new"))
            .none { it.exists() }) { "record deletion unavailable" }
    }
}

internal object AndroidLocalHints {
    private const val ALIAS = "drivelink.lab.session-hint.v1"
    private var owner: LocalHintStore? = null
    // One deferred worker, no polling, no wake lock, no disk I/O on timer/UI thread.
    private val executor by lazy {
        ScheduledThreadPoolExecutor(1) { task ->
            Thread(task, "drivelink-lab-expiry").apply { isDaemon = true }
        }.apply { removeOnCancelPolicy = true }
    }
    private val scheduler = ExpiryScheduler { delay, action ->
        val future = executor.schedule({ action() }, delay, TimeUnit.MILLISECONDS)
        ExpiryTicket { future.cancel(false) }
    }

    @Synchronized
    fun open(context: Context): LocalHintStore {
        owner?.let { return it }
        val app = context.applicationContext
        val record = AndroidHintRecord(File(app.noBackupFilesDir, "session-hint-v1"))
        // Retire any leftover from a previous process; never restore authority.
        record.delete()
        return LocalHintStore(record, HintCipher(::key), SystemClock::elapsedRealtime,
            scheduler = scheduler)
            .also { owner = it }
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        if (store.containsAlias(ALIAS)) {
            return store.getKey(ALIAS, null) as? SecretKey
                ?: error("unexpected keystore entry")
        }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setKeySize(256)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setRandomizedEncryptionRequired(true)
            .build())
        return generator.generateKey()
    }
}
