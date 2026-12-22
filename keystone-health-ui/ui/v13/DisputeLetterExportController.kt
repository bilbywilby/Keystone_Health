package com.keystone.health.ui.v13

// Pure-Kotlin export controller for the #6 dispute letter composer. Keeps the
// SAF/stream boundary behind ByteSink so the state machine (immutable digest
// snapshot, cancellation, retryable failures) runs on the JVM with no Android
// runtime. The Compose layer mirrors `state` into Compose state.

import java.io.IOException
import java.io.OutputStream

data class ExportSnapshot(
    val suggestedFileName: String,
    val bytes: ByteArray,
    val sha256Hex: String
) {
    companion object {
        /** Captures text, bytes and digest together so they can never drift. */
        fun capture(suggestedFileName: String, text: String): ExportSnapshot {
            val bytes = text.toByteArray(Charsets.UTF_8)
            return ExportSnapshot(
                suggestedFileName = suggestedFileName,
                bytes = bytes,
                sha256Hex = sha256Hex(bytes)
            )
        }
    }

    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (other !is ExportSnapshot) return false
        return suggestedFileName == other.suggestedFileName &&
            sha256Hex == other.sha256Hex &&
            bytes.contentEquals(other.bytes)
    }

    override fun hashCode(): Int {
        var result = suggestedFileName.hashCode()
        result = 31 * result + sha256Hex.hashCode()
        result = 31 * result + bytes.contentHashCode()
        return result
    }
}

sealed interface ExportResult {
    data object Cancelled : ExportResult
    data class Failure(val message: String, val retryable: Boolean = true) : ExportResult
    data class Success(val sha256Hex: String, val byteCount: Int) : ExportResult
}

data class ExportReceipt(val sha256Hex: String, val byteCount: Int)

data class DisputeLetterExportState(
    val pendingSnapshot: ExportSnapshot? = null,
    val isExporting: Boolean = false,
    val lastReceipt: ExportReceipt? = null,
    val lastError: String? = null
)

/** The only place that touches a ContentResolver output stream. */
fun interface ByteSink {
    @Throws(IOException::class, SecurityException::class)
    fun openOutputStream(): OutputStream?
}

class DisputeLetterExportController {

    var state: DisputeLetterExportState = DisputeLetterExportState()
        private set

    /** Freezes the current letter (name, bytes, digest) for the preview sheet. */
    fun openPreview(suggestedFileName: String, currentText: String): ExportSnapshot {
        val snapshot = ExportSnapshot.capture(suggestedFileName, currentText)
        state = state.copy(pendingSnapshot = snapshot, lastError = null)
        return snapshot
    }

    /**
     * Handles the SAF result. A null Uri or sink is a clean cancellation: the
     * pending snapshot and the previous receipt stay untouched for a retry.
     */
    fun onSafResult(targetUriPresent: Boolean, sink: ByteSink?): ExportResult {
        val snapshot = state.pendingSnapshot
            ?: return ExportResult.Failure("No export snapshot available", retryable = false)

        if (!targetUriPresent || sink == null) {
            state = state.copy(isExporting = false)
            return ExportResult.Cancelled
        }

        state = state.copy(isExporting = true, lastError = null)

        return try {
            val stream = sink.openOutputStream()
                ?: throw IOException("ContentResolver returned null OutputStream")
            stream.use { out ->
                out.write(snapshot.bytes)
                out.flush()
            }
            val receipt = ExportReceipt(
                sha256Hex = snapshot.sha256Hex,
                byteCount = snapshot.bytes.size
            )
            state = state.copy(
                pendingSnapshot = null,
                isExporting = false,
                lastReceipt = receipt,
                lastError = null
            )
            ExportResult.Success(receipt.sha256Hex, receipt.byteCount)
        } catch (e: IOException) {
            val message = e.message ?: "I/O error during export"
            state = state.copy(isExporting = false, lastError = message)
            ExportResult.Failure(message, retryable = true)
        } catch (e: SecurityException) {
            val message = e.message ?: "Permission denied during export"
            state = state.copy(isExporting = false, lastError = message)
            ExportResult.Failure(message, retryable = false)
        }
    }

    /** Invalidates the pending snapshot (template switch, seed change, dismiss). */
    fun dismissPreview() {
        state = state.copy(pendingSnapshot = null, isExporting = false)
    }
}
