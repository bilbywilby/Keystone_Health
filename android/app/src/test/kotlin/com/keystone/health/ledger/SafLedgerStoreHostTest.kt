package com.keystone.health.ledger

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.math.BigDecimal
import java.nio.charset.StandardCharsets
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

private class InMemoryOpener : StreamOpener {
    val blobs = mutableMapOf<String, ByteArray>()
    var failOnOpen = false

    override fun openInputStream(locator: String): InputStream? {
        if (failOnOpen) throw IOException("boom")
        val data = blobs[locator] ?: return null
        return ByteArrayInputStream(data)
    }

    override fun openOutputStream(locator: String): OutputStream? {
        if (failOnOpen) throw IOException("boom")
        return object : ByteArrayOutputStream() {
            override fun close() {
                super.close()
                blobs[locator] = toByteArray()
            }
        }
    }
}

class SafLedgerStoreHostTest {

    private val entry = ScrubbedLedgerEntry(
        claimId = "CLM-1",
        serviceCode = "99213",
        allowedAmount = BigDecimal("100.00"),
        paidAmount = BigDecimal("0.00"),
        denialCode = "CO-50",
        denialReason = "Medical necessity not established",
        scrubbed = true,
    )

    @Test
    fun exportsAndImportsWithinCap() {
        val opener = InMemoryOpener()
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        val exported = store.exportTo("ledger://a", listOf(entry))
        assertEquals(LedgerTransferResult.Success(1), exported)
        val imported = store.importFrom("ledger://a")
        assertEquals(LedgerTransferResult.Success(listOf(entry)), imported)
    }

    @Test
    fun exactByteCapSucceedsAndOneByteOverFails() {
        val opener = InMemoryOpener()
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        store.exportTo("ledger://exact", listOf(entry))
        val exactSize = opener.blobs.getValue("ledger://exact").size.toLong()

        val exactStore = SafLedgerStore(opener, maxBytes = exactSize)
        assertTrue(exactStore.importFrom("ledger://exact") is LedgerTransferResult.Success)

        val tightStore = SafLedgerStore(opener, maxBytes = exactSize - 1)
        val failure = tightStore.importFrom("ledger://exact") as LedgerTransferResult.Failure
        assertEquals("IMPORT_TOO_LARGE", failure.code)
    }

    @Test
    fun oversizedExportIsRejectedBeforeWriting() {
        val opener = InMemoryOpener()
        val store = SafLedgerStore(opener, maxBytes = 16)
        val result = store.exportTo("ledger://big", listOf(entry)) as LedgerTransferResult.Failure
        assertEquals("EXPORT_TOO_LARGE", result.code)
        assertTrue(opener.blobs.isEmpty())
    }

    @Test
    fun missingStreamIsReported() {
        val store = SafLedgerStore(InMemoryOpener(), maxBytes = 1000)
        val result = store.importFrom("ledger://missing") as LedgerTransferResult.Failure
        assertEquals("STREAM_UNAVAILABLE", result.code)
    }

    @Test
    fun ioExceptionIsReportedAsIoError() {
        val opener = InMemoryOpener()
        opener.failOnOpen = true
        val store = SafLedgerStore(opener, maxBytes = 1000)
        val result = store.importFrom("ledger://boom") as LedgerTransferResult.Failure
        assertEquals("IO_ERROR", result.code)
    }

    @Test
    fun zeroByteLedgerParsesAsNoEntries() {
        val opener = InMemoryOpener()
        opener.blobs["ledger://empty"] = ByteArray(0)
        val store = SafLedgerStore(opener, maxBytes = 1000)
        assertEquals(
            LedgerTransferResult.Success(emptyList<ScrubbedLedgerEntry>()),
            store.importFrom("ledger://empty"),
        )
    }

    @Test
    fun crlfLinesAreNormalized() {
        val opener = InMemoryOpener()
        val json = """{"claim_id":"CLM-2","service_code":"99214","allowed_amount":"10.00","paid_amount":"5.00","denial_code":null,"denial_reason":null,"scrubbed":true}"""
        opener.blobs["ledger://crlf"] = (json + "\r\n").toByteArray(StandardCharsets.UTF_8)
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        val result = store.importFrom("ledger://crlf") as LedgerTransferResult.Success
        assertEquals(1, result.value.size)
        assertEquals("CLM-2", result.value[0].claimId)
    }

    @Test
    fun piiBearingStreamIsRejectedByCodec() {
        val opener = InMemoryOpener()
        val json = """{"claim_id":"CLM-3","service_code":"99214","allowed_amount":"10.00","paid_amount":"0.00","denial_code":null,"denial_reason":null,"scrubbed":true,"ssn":"123-45-6789"}"""
        opener.blobs["ledger://pii"] = (json + "\n").toByteArray(StandardCharsets.UTF_8)
        val store = SafLedgerStore(opener, maxBytes = 10_000)
        val result = store.importFrom("ledger://pii") as LedgerTransferResult.Failure
        assertEquals("FORBIDDEN_PII_FIELD", result.code)
    }
}
