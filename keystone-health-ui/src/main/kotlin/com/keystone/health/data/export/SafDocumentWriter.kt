package com.keystone.health.data.export

// SAF document writer for the v1.3 export/intake flow.
//
// The payload is first staged in a private temp file, hashed, and only then
// streamed to the Storage Access Framework destination the patient chose. A
// failed write never leaves staging files behind, and the caller gets an exact
// SHA-256 of the bytes that were written so the record can be verified later.

import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.IOException
import java.io.OutputStream
import java.security.MessageDigest
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

sealed interface SafExportResult {
    data class Success(
        val destinationUri: Uri,
        val byteCount: Long,
        val sha256Hex: String
    ) : SafExportResult

    data class Failure(
        val reason: ExportFailureReason,
        val detail: String? = null
    ) : SafExportResult
}

enum class ExportFailureReason {
    STREAM_OPEN_FAILED,
    WRITE_FAILED,
    IO_ERROR
}

class SafDocumentWriter(
    private val contentResolver: ContentResolver,
    private val stagingDir: File,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
) {

    suspend fun writeUtf8Document(
        destinationUri: Uri,
        payload: String
    ): SafExportResult = withContext(ioDispatcher) {
        val bytes = payload.toByteArray(Charsets.UTF_8)
        val sha256 = sha256Hex(bytes)

        if (stagingDir.exists() && !stagingDir.isDirectory) {
            return@withContext SafExportResult.Failure(
                ExportFailureReason.IO_ERROR,
                "Staging path is not a directory: $stagingDir"
            )
        }
        if (!stagingDir.exists() && !stagingDir.mkdirs()) {
            return@withContext SafExportResult.Failure(
                ExportFailureReason.IO_ERROR,
                "Could not create staging directory: $stagingDir"
            )
        }

        var tempFile: File? = null
        try {
            tempFile = File.createTempFile("saf-export-", ".tmp", stagingDir)
            tempFile.writeBytes(bytes)

            val stream = openDestinationStream(destinationUri)
                ?: return@withContext SafExportResult.Failure(
                    ExportFailureReason.STREAM_OPEN_FAILED,
                    "Could not open an output stream for $destinationUri"
                )

            try {
                stream.use { out ->
                    out.write(bytes)
                    out.flush()
                }
            } catch (e: IOException) {
                return@withContext SafExportResult.Failure(
                    ExportFailureReason.WRITE_FAILED,
                    e.message ?: e::class.java.simpleName
                )
            }

            SafExportResult.Success(
                destinationUri = destinationUri,
                byteCount = bytes.size.toLong(),
                sha256Hex = sha256
            )
        } catch (e: IOException) {
            SafExportResult.Failure(
                ExportFailureReason.IO_ERROR,
                e.message ?: e::class.java.simpleName
            )
        } finally {
            tempFile?.delete()
        }
    }

    /**
     * Tries a truncating "wt" stream first (so re-exports do not append to an
     * old file) and falls back to the classic "w" mode for providers that
     * reject "wt". Both are mode-explicit on purpose: the one-argument
     * openOutputStream has legacy fallbacks that can return a no-op stream
     * instead of failing, which would hide an unwritable destination.
     */
    private fun openDestinationStream(uri: Uri): OutputStream? {
        for (mode in listOf("wt", "w")) {
            try {
                val stream = contentResolver.openOutputStream(uri, mode)
                if (stream != null) return stream
            } catch (e: Exception) {
                // Try the next mode; a null result means the open failed.
            }
        }
        return null
    }

    private fun sha256Hex(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256")
            .digest(bytes)
            .joinToString("") { "%02x".format(it) }
}
