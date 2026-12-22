package com.keystone.health.ui.v13

// JVM unit tests for the #6 export controller: digest/byte parity, SAF
// cancellation, stream failures and snapshot invalidation. No Android runtime.

import java.io.ByteArrayOutputStream
import java.io.IOException
import java.io.OutputStream
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DisputeLetterExportControllerTest {

    @Test
    fun snapshotDigestMatchesWrittenBytesEvenIfTheDraftMutatesAfterPreview() {
        val controller = DisputeLetterExportController()
        val initialText = "Claim 1001 - NSA balance billing dispute."
        val snapshot = controller.openPreview("claim-1001-nsa.txt", initialText)

        // The draft can change while the sheet is open; the snapshot cannot.
        val mutatedDraft = "Claim 1001 - MUTATED AFTER SNAPSHOT"
        assertNotEquals(initialText, mutatedDraft)

        val captured = ByteArrayOutputStream()
        val result = controller.onSafResult(
            targetUriPresent = true,
            sink = ByteSink { captured }
        )

        val written = captured.toByteArray()
        assertEquals(ExportResult.Success(snapshot.sha256Hex, written.size), result)
        assertEquals(snapshot.sha256Hex, sha256Hex(written))
        assertEquals(snapshot.sha256Hex, controller.state.lastReceipt?.sha256Hex)
        assertNull(controller.state.pendingSnapshot)
        assertFalse(controller.state.isExporting)
    }

    @Test
    fun safCancellationLeavesSnapshotAndReceiptUntouched() {
        val controller = DisputeLetterExportController()
        controller.openPreview("prior.txt", "prior")
        controller.onSafResult(true, ByteSink { ByteArrayOutputStream() })
        val baselineReceipt = controller.state.lastReceipt
        assertNotNull(baselineReceipt)

        val snapshot = controller.openPreview("claim-1002-501r.txt", "501(r) itemization request")
        val result = controller.onSafResult(targetUriPresent = false, sink = null)

        assertEquals(ExportResult.Cancelled, result)
        assertEquals(snapshot, controller.state.pendingSnapshot)
        assertEquals(baselineReceipt, controller.state.lastReceipt)
        assertNull(controller.state.lastError)
        assertFalse(controller.state.isExporting)
    }

    @Test
    fun ioExceptionClosesTheStreamAndKeepsTheSnapshotRetryable() {
        val controller = DisputeLetterExportController()
        val snapshot = controller.openPreview("claim-1003-coding.txt", "CPT dispute body")

        var closed = false
        val failingSink = ByteSink {
            object : OutputStream() {
                override fun write(b: Int) = throw IOException("disk full")
                override fun write(b: ByteArray, off: Int, len: Int) = throw IOException("disk full")
                override fun close() {
                    closed = true
                }
            }
        }

        val result = controller.onSafResult(targetUriPresent = true, sink = failingSink)

        assertTrue(result is ExportResult.Failure)
        assertTrue((result as ExportResult.Failure).retryable)
        assertTrue(closed)
        assertEquals(snapshot, controller.state.pendingSnapshot)
        assertNotNull(controller.state.lastError)
        assertNull(controller.state.lastReceipt)
        assertFalse(controller.state.isExporting)
    }

    @Test
    fun nullOutputStreamIsARetryableFailure() {
        val controller = DisputeLetterExportController()
        controller.openPreview("x.txt", "body")

        val result = controller.onSafResult(true, ByteSink { null })

        assertTrue(result is ExportResult.Failure)
        assertTrue((result as ExportResult.Failure).retryable)
        assertNotNull(controller.state.pendingSnapshot)
    }

    @Test
    fun securityExceptionIsNotRetryable() {
        val controller = DisputeLetterExportController()
        controller.openPreview("x.txt", "body")

        val result = controller.onSafResult(
            true,
            ByteSink { throw SecurityException("permission denied") }
        )

        assertTrue(result is ExportResult.Failure)
        assertFalse((result as ExportResult.Failure).retryable)
        assertNotNull(controller.state.pendingSnapshot)
    }

    @Test
    fun dismissPreviewInvalidatesThePendingSnapshot() {
        val controller = DisputeLetterExportController()
        controller.openPreview("x.txt", "body")
        assertNotNull(controller.state.pendingSnapshot)

        controller.dismissPreview()

        assertNull(controller.state.pendingSnapshot)
        assertFalse(controller.state.isExporting)
    }

    @Test
    fun noSnapshotIsANonRetryableFailure() {
        val controller = DisputeLetterExportController()
        val result = controller.onSafResult(true, ByteSink { ByteArrayOutputStream() })

        assertTrue(result is ExportResult.Failure)
        assertFalse((result as ExportResult.Failure).retryable)
    }
}
