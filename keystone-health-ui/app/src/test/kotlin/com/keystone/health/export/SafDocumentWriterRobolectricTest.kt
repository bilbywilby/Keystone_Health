package com.keystone.health.export

import android.net.Uri
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.io.ByteArrayOutputStream

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class SafDocumentWriterRobolectricTest {

    @Test
    fun writeUtf8_writesThroughContentResolver_andReturnsDigest() {
        val context = ApplicationProvider.getApplicationContext<android.app.Application>()
        val resolver = context.contentResolver
        val shadow = shadowOf(resolver)
        val uri = Uri.parse("content://com.keystone.test/export.txt")
        val out = ByteArrayOutputStream()
        shadow.registerOutputStream(uri, out)

        val result = SafDocumentWriter.writeUtf8(
            resolver = resolver,
            uri = uri,
            text = "audit summary\n",
            cacheDir = context.cacheDir,
        )

        assertEquals("audit summary\n", out.toString(Charsets.UTF_8.name()))
        assertEquals(14L, result.bytesWritten)
        assertEquals(SafDocumentWriter.sha256Hex("audit summary\n".toByteArray(Charsets.UTF_8)), result.sha256Hex)

        // temp files cleaned
        val leftovers = context.cacheDir.listFiles()?.filter { it.name.startsWith("keystone-export-") }.orEmpty()
        assertTrue("no lingering temp files: $leftovers", leftovers.isEmpty())
    }
}
