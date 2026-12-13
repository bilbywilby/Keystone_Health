package com.keystone.health

import java.math.BigDecimal
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class IngestionChecksTest {

    @Test
    fun vagueOrEmptyDenialReasonsAreFlagged() {
        val vague = listOf(
            null, "", "   ", "n/a", "NA", "other", "  miscellaneous  ",
            "pending", "other / n/a", "brief",
        )
        for (reason in vague) {
            assertTrue("expected vague: $reason", IngestionChecks.isVagueDenialReason(reason))
        }
    }

    @Test
    fun specificDenialReasonsAreAccepted() {
        val specific = listOf(
            "Out-of-network emergency facility claim subject to PA SB 1071 coinsurance review",
            "Missing signed Advance Beneficiary Notice on file for non-covered outpatient service",
            "NCCI PTP column 1/column 2 edit active on date of service without modifier 59",
        )
        for (reason in specific) {
            assertFalse("expected specific: $reason", IngestionChecks.isVagueDenialReason(reason))
        }
    }

    @Test
    fun unexplainedZeroPaymentIsFlagged() {
        assertTrue(
            IngestionChecks.hasZeroPaymentAnomaly(
                BigDecimal("220.00"), BigDecimal("0.00"), null
            )
        )
        assertTrue(
            IngestionChecks.hasZeroPaymentAnomaly(
                BigDecimal("220.00"), BigDecimal("0.00"), "   "
            )
        )
    }

    @Test
    fun explainedZeroPaymentOrPositivePaymentIsNotFlagged() {
        assertFalse(
            IngestionChecks.hasZeroPaymentAnomaly(
                BigDecimal("220.00"), BigDecimal("0.00"), "CO-45"
            )
        )
        assertFalse(
            IngestionChecks.hasZeroPaymentAnomaly(
                BigDecimal("0.00"), BigDecimal("0.00"), null
            )
        )
        assertFalse(
            IngestionChecks.hasZeroPaymentAnomaly(
                BigDecimal("220.00"), BigDecimal("180.00"), null
            )
        )
    }
}
