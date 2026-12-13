package com.keystone.health.ledger

import android.content.ContentResolver
import android.net.Uri
import java.io.BufferedReader
import java.io.InputStreamReader
import java.nio.charset.StandardCharsets

/**
 * Streams scrubbed ledger JSONL to/from SAF URIs with a strict byte cap.
 * Uses only the Android framework ContentResolver (no storage permission).
 */
class SafLedgerStore(
    private val contentResolver: ContentResolver,
    private val codec: ScrubbedLedgerCodec = ScrubbedLedgerCodec(),
    private val maxBytes: Long = 2L * 1024L * 1024L,
) {
    fun exportToUri(
        uri: Uri,
        entries: List<ScrubbedLedgerEntry>,
    ): LedgerTransferResult<Int> {
        val serialized = when (val encoded = codec.serializeJsonl(entries)) {
            is LedgerTransferResult.Failure -> return encoded
            is LedgerTransferResult.Success -> encoded.value
        }
        val bytes = serialized.toByteArray(StandardCharsets.UTF_8)
        if (bytes.size.toLong() > maxBytes) {
            return LedgerTransferResult.Failure(
                "EXPORT_TOO_LARGE",
                "Serialized payload (${bytes.size} bytes) exceeds maxBytes ($maxBytes)",
            )
        }
        return try {
            val stream = contentResolver.openOutputStream(uri, "wt")
                ?: return LedgerTransferResult.Failure(
                    "STREAM_UNAVAILABLE", "Unable to open output stream for URI"
                )
            stream.use { out ->
                out.write(bytes)
                out.flush()
            }
            LedgerTransferResult.Success(entries.size)
        } catch (exc: Exception) {
            LedgerTransferResult.Failure(
                "IO_ERROR",
                "Failed writing scrubbed ledger: ${exc.message ?: "unknown error"}",
            )
        }
    }

    fun importFromUri(uri: Uri): LedgerTransferResult<List<ScrubbedLedgerEntry>> {
        val text = try {
            val stream = contentResolver.openInputStream(uri)
                ?: return LedgerTransferResult.Failure(
                    "STREAM_UNAVAILABLE", "Unable to open input stream for URI"
                )
            var totalBytes = 0L
            val builder = StringBuilder()
            BufferedReader(InputStreamReader(stream, StandardCharsets.UTF_8)).use { reader ->
                var line: String? = reader.readLine()
                while (line != null) {
                    totalBytes += line.toByteArray(StandardCharsets.UTF_8).size.toLong() + 1L
                    if (totalBytes > maxBytes) {
                        return LedgerTransferResult.Failure(
                            "IMPORT_TOO_LARGE",
                            "Input stream exceeds maxBytes ($maxBytes)",
                        )
                    }
                    builder.append(line).append('\n')
                    line = reader.readLine()
                }
            }
            builder.toString()
        } catch (exc: Exception) {
            return LedgerTransferResult.Failure(
                "IO_ERROR",
                "Failed reading ledger stream: ${exc.message ?: "unknown error"}",
            )
        }
        return codec.parseJsonl(text)
    }
}
