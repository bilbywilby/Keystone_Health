package com.keystone.health.ui.audit

// JVM unit tests for the PA rate-filing placeholder models.
// Pure Kotlin/JDK - no Android, no network.

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class RateFilingModelsTest {

    @Test
    fun samplesAreValidAndCarrySourceMetadata() {
        assertTrue(PaRateFilings.samples.isNotEmpty())
        PaRateFilings.samples.forEach { filing ->
            assertTrue(filing.ratingArea.matches(Regex("^RA[1-9]$")))
            assertTrue(filing.approvedIncreasePct <= filing.requestedIncreasePct)
            assertTrue(filing.sourceLabel.isNotBlank())
            assertTrue(filing.lastUpdatedIso.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$")))
        }
    }

    @Test
    fun forRatingAreasFiltersAndSorts() {
        val selected = PaRateFilings.forRatingAreas(PaRateFilings.samples, listOf("RA1", "RA7"))
        assertTrue(selected.all { it.ratingArea == "RA1" || it.ratingArea == "RA7" })
        assertEquals(selected.sortedWith(compareBy({ it.ratingArea }, { it.carrierName }, { it.metalTier.ordinal })), selected)
        assertEquals(3, selected.size)
    }

    @Test
    fun averageApprovedPctIsExact() {
        val average = PaRateFilings.averageApprovedPct(PaRateFilings.samples)
        val expected = PaRateFilings.samples
            .fold(BigDecimal.ZERO) { acc, item -> acc + item.approvedIncreasePct }
            .divide(BigDecimal(PaRateFilings.samples.size), 2, java.math.RoundingMode.HALF_UP)
        assertEquals(expected, average)
        assertEquals(BigDecimal.ZERO.setScale(2), PaRateFilings.averageApprovedPct(emptyList()))
    }

    @Test
    fun approvedCannotExceedRequested() {
        try {
            PaRateFiling(
                filingId = "RF-BAD",
                carrierName = "Example Carrier",
                ratingArea = "RA1",
                metalTier = MetalTier.SILVER,
                planYear = 2027,
                requestedIncreasePct = BigDecimal("5.00"),
                approvedIncreasePct = BigDecimal("6.00"),
                effectiveDateIso = "2027-01-01",
                sourceLabel = "test",
                lastUpdatedIso = "2026-12-21"
            )
            fail("expected IllegalArgumentException")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun invalidRatingAreaOrDateIsRejected() {
        try {
            PaRateFiling(
                filingId = "RF-BAD",
                carrierName = "Example Carrier",
                ratingArea = "RA10",
                metalTier = MetalTier.SILVER,
                planYear = 2027,
                requestedIncreasePct = BigDecimal("5.00"),
                approvedIncreasePct = BigDecimal("4.00"),
                effectiveDateIso = "2027-01-01",
                sourceLabel = "test",
                lastUpdatedIso = "2026-12-21"
            )
            fail("expected IllegalArgumentException")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }
}
