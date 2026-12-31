package com.antigem.directbill

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class DirectBillProvenanceTest {
    @Test
    fun validHttpsProvenancePasses() {
        val provenance = DirectBillBenchmarkProvenance(
            sourceName = "PA Posted Price",
            sourceUrl = "https://example.org/price",
            retrievedDateIso = "2026-12-31",
            effectiveDateIso = "2026-12-31",
            sha256Hex = "a".repeat(64),
        )
        assertNull(provenance.validate())
    }

    @Test
    fun httpProvenanceFailsClosed() {
        val provenance = DirectBillBenchmarkProvenance(
            sourceName = "PA Posted Price",
            sourceUrl = "http://example.org/price",
            retrievedDateIso = "2026-12-31",
            effectiveDateIso = "2026-12-31",
            sha256Hex = "a".repeat(64),
        )
        assertEquals("Benchmark source must use HTTPS", provenance.validate())
    }

    @Test
    fun invalidDigestFailsClosed() {
        val provenance = DirectBillBenchmarkProvenance(
            sourceName = "PA Posted Price",
            sourceUrl = "https://example.org/price",
            retrievedDateIso = "2026-12-31",
            effectiveDateIso = "2026-12-31",
            sha256Hex = "abc",
        )
        assertEquals("Source digest must be 64 hex characters", provenance.validate())
    }
}
