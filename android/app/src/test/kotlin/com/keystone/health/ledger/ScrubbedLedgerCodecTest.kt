package com.keystone.health.ledger

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ScrubbedLedgerCodecTest {
    private val codec = ScrubbedLedgerCodec()

    @Test
    fun roundTripsScrubbedEntriesThroughJsonl() {
        val original = listOf(
            ScrubbedLedgerEntry(
                claimId = "CLM-1001",
                serviceCode = "99213",
                allowedAmount = BigDecimal("145.50"),
                paidAmount = BigDecimal("0.00"),
                denialCode = "CO-50",
                denialReason = "Medical necessity criteria not met",
                scrubbed = true,
            )
        )

        val serialized = codec.serializeJsonl(original)
        assertTrue(serialized is LedgerTransferResult.Success)
        val jsonl = (serialized as LedgerTransferResult.Success).value

        val parsed = codec.parseJsonl(jsonl)
        assertTrue(parsed is LedgerTransferResult.Success)
        assertEquals(original, (parsed as LedgerTransferResult.Success).value)
    }

    @Test
    fun rejectsUnscrubbedEntryOnExport() {
        val unscrubbed = listOf(
            ScrubbedLedgerEntry(
                claimId = "CLM-1002",
                serviceCode = "97110",
                allowedAmount = BigDecimal("80.00"),
                paidAmount = BigDecimal("80.00"),
                denialCode = null,
                denialReason = null,
                scrubbed = false,
            )
        )

        val result = codec.serializeJsonl(unscrubbed)
        assertTrue(result is LedgerTransferResult.Failure)
        assertEquals(
            "UNSCRUBBED_ENTRY", (result as LedgerTransferResult.Failure).code
        )
    }

    @Test
    fun rejectsForbiddenPiiFieldOnImport() {
        val maliciousLine =
            """{"claim_id":"CLM-1003","service_code":"99214","allowed_amount":"120.00","paid_amount":"0.00","denial_code":null,"denial_reason":null,"scrubbed":true,"ssn":"123-45-6789"}"""
        val result = codec.parseJsonl(maliciousLine)
        assertTrue(result is LedgerTransferResult.Failure)
        assertEquals(
            "FORBIDDEN_PII_FIELD", (result as LedgerTransferResult.Failure).code
        )
    }

    @Test
    fun rejectsNegativeAmountOnImport() {
        val badAmount =
            """{"claim_id":"CLM-1004","service_code":"99214","allowed_amount":"-10.00","paid_amount":"0.00","denial_code":null,"denial_reason":null,"scrubbed":true}"""
        val result = codec.parseJsonl(badAmount)
        assertTrue(result is LedgerTransferResult.Failure)
        assertEquals(
            "NEGATIVE_AMOUNT", (result as LedgerTransferResult.Failure).code
        )
    }

    @Test
    fun rejectsOversizedLineAndUnscrubbedImport() {
        val longLine = "{\"claim_id\":\"CLM-1\"," + "x".repeat(20_000) + "}"
        assertEquals(
            "LINE_TOO_LONG",
            (codec.parseJsonl(longLine) as LedgerTransferResult.Failure).code,
        )

        val unscrubbed =
            """{"claim_id":"CLM-1005","service_code":"99213","allowed_amount":"10.00","paid_amount":"0.00","denial_code":null,"denial_reason":null,"scrubbed":false}"""
        assertEquals(
            "UNSCRUBBED_IMPORT",
            (codec.parseJsonl(unscrubbed) as LedgerTransferResult.Failure).code,
        )
    }
}
