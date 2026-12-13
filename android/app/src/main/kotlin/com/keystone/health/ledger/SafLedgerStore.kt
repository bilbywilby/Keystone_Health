package com.keystone.health.ledger

import android.content.ContentResolver
import android.net.Uri
import java.io.BufferedReader
import java.io.InputStream
import java.io.InputStreamReader
import java.io.OutputStream
import java.nio.charset.StandardCharsets

/** Abstraction over stream access so [SafLedgerStore] is host-testable. */
interface StreamOpener {
    fun openInputStream(locator: String): InputStream?
    fun openOutputStream(locator: String): OutputStream?
}

/** SAF-backed [StreamOpener] using [ContentResolver] (no storage permission). */
class ContentResolverStreamOpener(
    private val contentResolver: ContentResolver,
) : StreamOpener {
    override fun openInputStream(locator: String): InputStream? =
        contentResolver.openInputStream(Uri.parse(locator))

    override fun openOutputStream(locator: String): OutputStream? =
        contentResolver.openOutputStream(Uri.parse(locator), "wt")
}

/**
 * Streams scrubbed ledger JSONL through SAF with a strict byte cap.
 *
 * The [StreamOpener] constructor keeps the cap and error behavior testable on
 * the host JVM without a device.
 */
class SafLedgerStore private constructor(
    private val opener: StreamOpener,
    private val codec: ScrubbedLedgerCodec,
    private val maxBytes: Long,
) {
    constructor(
        contentResolver: ContentResolver,
        codec: ScrubbedLedgerCodec = ScrubbedLedgerCodec(),
        maxBytes: Long = 2L * 1024L * 1024L,
    ) : this(ContentResolverStreamOpener(contentResolver), codec, maxBytes)

    constructor(
        opener: StreamOpener,
        codec: ScrubbedLedgerCodec = ScrubbedLedgerCodec(),
        maxBytes: Long = 2L * 1024L * 1024L,
    ) : this(opener, codec, maxBytes)

    fun exportToUri(
        uri: Uri,
        entries: List<ScrubbedLedgerEntry>,
    ): LedgerTransferResult<Int> = exportTo(uri.toString(), entries)

    fun importFromUri(uri: Uri): LedgerTransferResult<List<ScrubbedLedgerEntry>> =
        importFrom(uri.toString())

    fun exportTo(
        locator: String,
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
            val stream = opener.openOutputStream(locator)
                ?: return LedgerTransferResult.Failure(
                    "STREAM_UNAVAILABLE", "Unable to open output stream for $locator"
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

    fun importFrom(locator: String): LedgerTransferResult<List<ScrubbedLedgerEntry>> {
        val text = try {
            val stream = opener.openInputStream(locator)
                ?: return LedgerTransferResult.Failure(
                    "STREAM_UNAVAILABLE", "Unable to open input stream for $locator"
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
