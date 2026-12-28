package com.keystone.health.export

import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.IOException
import java.io.OutputStream
import java.security.MessageDigest

/**
 * SAF export helper.
 *
 * Contract:
 * - stage UTF-8 bytes in a private cache temp file
 * - flush + fd.sync() via FileOutputStream.fd.sync()
 * - record SHA-256 digest of staged bytes
 * - stream to ContentResolver.openOutputStream(uri, "wt")
 * - on write/truncation failure, retry once with "w" then fail
 * - delete temp file in finally
 */
object SafDocumentWriter {

    data class ExportResult(
        val uri: Uri?,
        val bytesWritten: Long,
        val sha256Hex: String,
    )

    fun sha256Hex(bytes: ByteArray): String {
        val md = MessageDigest.getInstance("SHA-256")
        val digest = md.digest(bytes)
        return digest.joinToString("") { "%02x".format(it) }
    }

    @Throws(IOException::class)
    fun writeUtf8(
        resolver: ContentResolver,
        uri: Uri,
        text: String,
        cacheDir: File,
        filePrefix: String = "keystone-export-",
    ): ExportResult {
        val r = writeUtf8Bytes(
            bytes = text.toByteArray(Charsets.UTF_8),
            cacheDir = cacheDir,
            filePrefix = filePrefix,
            openOutput = { mode ->
                resolver.openOutputStream(uri, mode)
                    ?: throw IOException("ContentResolver returned null OutputStream for mode=$mode")
            },
        )
        return r.copy(uri = uri)
    }

    @Throws(IOException::class)
    internal fun writeUtf8Bytes(
        bytes: ByteArray,
        cacheDir: File,
        filePrefix: String = "keystone-export-",
        openOutput: (String) -> OutputStream,
    ): ExportResult {
        val digest = sha256Hex(bytes)
        val temp = File.createTempFile(filePrefix, ".tmp", cacheDir)
        try {
            // Private cache temp file: owner-only (not world-readable).
            temp.setReadable(false, false)
            temp.setWritable(false, false)
            temp.setReadable(true, true)
            temp.setWritable(true, true)

            java.io.FileOutputStream(temp).use { fos ->
                fos.write(bytes)
                fos.flush()
                fos.fd.sync()
            }

            var lastError: IOException? = null
            for (mode in listOf("wt", "w")) {
                try {
                    openOutput(mode).use { stream ->
                        stream.write(bytes)
                        stream.flush()
                    }
                    return ExportResult(uri = null, bytesWritten = bytes.size.toLong(), sha256Hex = digest)
                } catch (e: IOException) {
                    lastError = e
                    // Retry once with "w" (truncation/fd mode fallback) on first failure.
                    if (mode == "w") throw e
                }
            }
            throw lastError ?: IOException("Unknown SAF write failure")
        } finally {
            if (temp.exists() && !temp.delete()) {
                // Best-effort; private cache file should not linger.
                temp.deleteOnExit()
            }
        }
    }
}
