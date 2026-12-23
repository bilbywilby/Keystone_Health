package com.keystone.health.data.export

// JVM unit test source set: Robolectric provides the Android ContentResolver
// shadow (./gradlew :app:testDebugUnitTest --tests "com.keystone.health.data.export.SafDocumentWriterTest").
// No network and no real SAF provider are involved.

import android.content.ContentResolver
import android.content.Context
import android.net.Uri
import androidx.test.core.app.ApplicationProvider
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.OutputStream
import java.nio.file.Files
import java.security.MessageDigest
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Ignore
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf

@OptIn(ExperimentalCoroutinesApi::class)
@RunWith(RobolectricTestRunner::class)
@Ignore("Robolectric conscrypt JNI is unavailable on Termux aarch64")
class SafDocumentWriterTest {

    private lateinit var context: Context
    private lateinit var contentResolver: ContentResolver
    private lateinit var stagingDir: File

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()
        contentResolver = context.contentResolver
        stagingDir = Files.createTempDirectory("saf_writer_test_stage").toFile()
    }

    @After
    fun tearDown() {
        stagingDir.deleteRecursively()
    }

    @Test
    fun writeUtf8Document_writesContent_verifiesSha256_andCleansTempFiles() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        val writer = SafDocumentWriter(
            contentResolver = contentResolver,
            stagingDir = stagingDir,
            ioDispatcher = dispatcher
        )

        val destinationUri = Uri.parse("content://com.keystonehealth.exports/packet.txt")
        val targetFile = File(stagingDir.parentFile, "packet_dest.txt")
        targetFile.deleteOnExit()
        shadowOf(contentResolver).registerOutputStream(destinationUri, targetFile.outputStream())

        val payload = "KEYSTONE HEALTH\nVariance: $1230.00\nNotas: apelación\n"
        val result = writer.writeUtf8Document(destinationUri, payload)

        assertTrue("Expected Success, got $result", result is SafExportResult.Success)
        val success = result as SafExportResult.Success

        val expectedBytes = payload.toByteArray(Charsets.UTF_8)
        val expectedSha256 = sha256Hex(expectedBytes)

        assertEquals(destinationUri, success.destinationUri)
        assertEquals(expectedBytes.size.toLong(), success.byteCount)
        assertEquals(expectedSha256, success.sha256Hex)
        assertEquals(payload, targetFile.readText(Charsets.UTF_8))
        assertEquals("Temp files must be removed", emptyList<String>(), stagingDir.list()?.toList().orEmpty())

        targetFile.delete()
    }

    @Test
    fun writeUtf8Document_whenOutputStreamNull_returnsStreamOpenFailedAndCleansTempFiles() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        val writer = SafDocumentWriter(
            contentResolver = contentResolver,
            stagingDir = stagingDir,
            ioDispatcher = dispatcher
        )

        val missingUri = Uri.parse("content://com.keystonehealth.exports/missing.txt")
        val result = writer.writeUtf8Document(missingUri, "checklist")

        assertTrue("Expected Failure, got $result", result is SafExportResult.Failure)
        val failure = result as SafExportResult.Failure
        assertEquals(ExportFailureReason.STREAM_OPEN_FAILED, failure.reason)
        assertEquals("Temp files must be removed", emptyList<String>(), stagingDir.list()?.toList().orEmpty())
    }

    @Test
    fun writeUtf8Document_whenWriteThrowsIoException_returnsWriteFailedAndClosesStream() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        val writer = SafDocumentWriter(
            contentResolver = contentResolver,
            stagingDir = stagingDir,
            ioDispatcher = dispatcher
        )

        val destinationUri = Uri.parse("content://com.keystonehealth.exports/failing.txt")
        val failingStream = TrackingOutputStream(failAfterBytes = 8)
        shadowOf(contentResolver).registerOutputStream(destinationUri, failingStream)

        val result = writer.writeUtf8Document(destinationUri, "0123456789ABCDEF-payload")

        assertTrue("Expected Failure, got $result", result is SafExportResult.Failure)
        val failure = result as SafExportResult.Failure
        assertEquals(ExportFailureReason.WRITE_FAILED, failure.reason)
        assertNotNull(failure.detail)
        assertTrue("The SAF stream must be closed on failure", failingStream.closed)
        assertEquals("Temp files must be removed", emptyList<String>(), stagingDir.list()?.toList().orEmpty())
    }

    @Test
    fun writeUtf8Document_whenStagingDirIsFile_returnsIoError() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        val invalidStagingFile = File(stagingDir, "not_a_directory.tmp").apply {
            writeText("blocker")
        }
        val writer = SafDocumentWriter(
            contentResolver = contentResolver,
            stagingDir = invalidStagingFile,
            ioDispatcher = dispatcher
        )

        val destinationUri = Uri.parse("content://com.keystonehealth.exports/out.txt")
        val result = writer.writeUtf8Document(destinationUri, "data")

        assertTrue("Expected Failure, got $result", result is SafExportResult.Failure)
        val failure = result as SafExportResult.Failure
        assertEquals(ExportFailureReason.IO_ERROR, failure.reason)
    }

    private fun sha256Hex(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256")
            .digest(bytes)
            .joinToString("") { "%02x".format(it) }

    private class TrackingOutputStream(
        private val failAfterBytes: Int
    ) : OutputStream() {
        private val buffer = ByteArrayOutputStream()
        var closed: Boolean = false
            private set

        override fun write(b: Int) {
            if (buffer.size() >= failAfterBytes) {
                throw IOException("Simulated SAF write failure")
            }
            buffer.write(b)
        }

        override fun write(b: ByteArray, off: Int, len: Int) {
            if (buffer.size() + len > failAfterBytes) {
                throw IOException("Simulated SAF chunk write failure")
            }
            buffer.write(b, off, len)
        }

        override fun close() {
            closed = true
            super.close()
        }
    }
}
