package com.keystone.health.export

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.nio.file.Files

class SafDocumentWriterTest {

    @Test
    fun sha256Hex_knownVector() {
        val digest = SafDocumentWriter.sha256Hex("hello\n".toByteArray(Charsets.UTF_8))
        // sha256("hello\n") known value
        val expected = MessageDigestKnown.helloNewlineSha256
        assertEquals(expected, digest)
    }

    @Test
    fun writeUtf8Bytes_writesAndCleansTemp() {
        val cacheDir = Files.createTempDirectory("kh_saf").toFile()
        val out = ByteArrayOutputStream()
        val tempBefore = cacheDir.listFiles()?.toList().orEmpty()

        val result = SafDocumentWriter.writeUtf8Bytes(
            bytes = "audit summary".toByteArray(Charsets.UTF_8),
            cacheDir = cacheDir,
            filePrefix = "tmp-",
            openOutput = { _ -> out },
        )

        assertEquals("audit summary", out.toString(Charsets.UTF_8.name()))
        assertEquals(13L, result.bytesWritten)
        assertEquals(SafDocumentWriter.sha256Hex("audit summary".toByteArray(Charsets.UTF_8)), result.sha256Hex)

        val tempAfter = cacheDir.listFiles()?.toList().orEmpty()
        // no lingering temp files
        val newFiles = tempAfter.filter { it !in tempBefore }
        assertTrue("temp files should be deleted: $newFiles", newFiles.isEmpty())
    }

    @Test
    fun writeUtf8Bytes_fallsBackToWOnTruncationIOException() {
        val cacheDir = Files.createTempDirectory("kh_saf").toFile()
        val out = ByteArrayOutputStream()
        val modes = mutableListOf<String>()

        val result = SafDocumentWriter.writeUtf8Bytes(
            bytes = "ok".toByteArray(Charsets.UTF_8),
            cacheDir = cacheDir,
            openOutput = { mode ->
                modes.add(mode)
                if (mode == "wt") throw IOException("simulated truncation failure")
                out
            },
        )

        assertEquals(listOf("wt", "w"), modes)
        assertEquals("ok", out.toString(Charsets.UTF_8.name()))
        assertEquals(2L, result.bytesWritten)
    }
}

private object MessageDigestKnown {
    // printf 'hello\n' | sha256sum
    const val helloNewlineSha256: String = "5891b5b522d5df086d0ff0b110fbd9d21bb4fc7163af34d08286a2e846f6be03"
}
