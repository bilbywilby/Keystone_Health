package com.keystone.health.ui.v13

// JVM unit tests for the variance waterfall math and SB 88 checks.
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class VarianceWaterfallModelsTest {

    private fun line(
        id: String = "CLM-T-1",
        date: String = "2026-11-04",
        category: PaClaimCategory = PaClaimCategory.OTHER,
        plan: PaPlanType = PaPlanType.COMMERCIAL,
        billed: Long = 100000,
        allowed: Long = 80000,
        paid: Long = 60000,
        share: Long = 20000
    ) = PaClaimLine(
        claimId = id,
        serviceDateIso = date,
        category = category,
        planType = plan,
        billedCents = billed,
        allowedCents = allowed,
        insurerPaidCents = paid,
        patientShareCents = share
    )

    @Test
    fun sb88AppliesOnlyToStateRegulatedBreastImagingOnOrAfterTheEffectiveDate() {
        assertFalse(sb88Applies(line(date = "2025-06-12", category = PaClaimCategory.BREAST_DIAGNOSTIC)))
        assertTrue(sb88Applies(line(date = "2025-06-13", category = PaClaimCategory.BREAST_DIAGNOSTIC)))
        assertTrue(sb88Applies(line(date = "2026-01-01", category = PaClaimCategory.BREAST_DIAGNOSTIC, plan = PaPlanType.PENNIE)))
        assertFalse(sb88Applies(line(date = "2026-01-01", category = PaClaimCategory.BREAST_DIAGNOSTIC, plan = PaPlanType.ERISA)))
        assertFalse(sb88Applies(line(date = "2026-01-01", category = PaClaimCategory.OTHER)))
    }

    @Test
    fun expectedShareIsAllowedMinusPaidExceptForSb88() {
        assertEquals(20000L, expectedPatientShareCents(line()))
        assertEquals(0L, expectedPatientShareCents(line(paid = 90000)))
        assertEquals(
            0L,
            expectedPatientShareCents(
                line(category = PaClaimCategory.BREAST_DIAGNOSTIC, share = 6000)
            )
        )
    }

    @Test
    fun buildWaterfallFlagsFinancialInvariantViolations() {
        val overBilled = buildWaterfall(
            listOf(line(billed = 70000, allowed = 80000)),
            0L..0L
        ).rows.single()
        assertTrue(overBilled.flags.any { it.ruleId == "FIN-INVARIANT" && it.severity == FlagSeverity.ERROR })

        val overPaid = buildWaterfall(
            listOf(line(allowed = 60000, paid = 70000, share = 0)),
            0L..0L
        ).rows.single()
        assertTrue(overPaid.flags.any { it.ruleId == "FIN-INVARIANT" })

        val shareSum = buildWaterfall(
            listOf(line(allowed = 22000, paid = 18000, share = 5500)),
            0L..0L
        ).rows.single()
        assertTrue(shareSum.flags.any { it.ruleId == "FIN-SHARE-SUM" })
    }

    @Test
    fun buildWaterfallFlagsShareVarianceAndSb88Violations() {
        val over = buildWaterfall(listOf(line(allowed = 80000, paid = 60000, share = 25000)), 0L..0L).rows.single()
        assertTrue(over.flags.any { it.ruleId == "SHARE-OVER" && it.severity == FlagSeverity.WARN })
        assertEquals(5000L, over.shareVarianceCents)

        val under = buildWaterfall(listOf(line(allowed = 80000, paid = 60000, share = 15000)), 0L..0L).rows.single()
        assertTrue(under.flags.any { it.ruleId == "SHARE-UNDER" && it.severity == FlagSeverity.INFO })

        val sb88Violation = buildWaterfall(
            listOf(line(category = PaClaimCategory.BREAST_DIAGNOSTIC, share = 6000)),
            0L..0L
        ).rows.single()
        assertTrue(sb88Violation.flags.any { it.ruleId == "SB88-BREAST-SHARE" && it.severity == FlagSeverity.ERROR })

        val sb88Clean = buildWaterfall(
            listOf(line(category = PaClaimCategory.BREAST_DIAGNOSTIC, share = 0)),
            0L..0L
        ).rows.single()
        assertFalse(sb88Clean.flags.any { it.ruleId == "SB88-BREAST-SHARE" })
    }

    @Test
    fun creditRangeUsesBothHandlesAndNeverExceedsShare() {
        val subject = line(share = 6000)

        val full = buildWaterfall(listOf(subject), 0L..10000L).rows.single()
        assertEquals(6000L, full.creditCents)
        assertEquals(0L, full.adjustedPatientShareCents)

        val excludedByLower = buildWaterfall(listOf(subject), 7000L..10000L).rows.single()
        assertEquals(0L, excludedByLower.creditCents)
        assertEquals(6000L, excludedByLower.adjustedPatientShareCents)

        val cappedByUpper = buildWaterfall(listOf(subject), 0L..2000L).rows.single()
        assertEquals(2000L, cappedByUpper.creditCents)
        assertEquals(4000L, cappedByUpper.adjustedPatientShareCents)
    }

    @Test
    fun summaryTotalsAndCountsAreExact() {        val lines = listOf(
            line(id = "A", billed = 100000, allowed = 80000, paid = 60000, share = 20000),
            line(id = "B", billed = 50000, allowed = 40000, paid = 30000, share = 10000),
            line(id = "C", category = PaClaimCategory.BREAST_DIAGNOSTIC, billed = 30000, allowed = 20000, paid = 15000, share = 5000)
        )
        val summary = buildWaterfall(lines, 0L..5000L)

        assertEquals(180000L, summary.billedCents)
        assertEquals(140000L, summary.allowedCents)
        assertEquals(105000L, summary.paidCents)
        assertEquals(35000L, summary.rawPatientShareCents)
        assertEquals(10000L, summary.creditCents)
        assertEquals(25000L, summary.adjustedPatientShareCents)
        assertEquals(1, summary.sb88Lines)
        assertEquals(1, summary.sb88Violations)
        assertEquals(0, summary.invariantFlagCount)
        assertEquals(0, summary.shareSumMismatchCount)
    }

    @Test
    fun modeledCreditNeverMasksFinancialFlags() {
        val summary = buildWaterfall(
            listOf(line(allowed = 22000, paid = 18000, share = 5500)),
            0L..5500L
        )
        val row = summary.rows.single()

        assertEquals(5500L, row.creditCents)
        assertEquals(0L, row.adjustedPatientShareCents)
        assertTrue("FIN-SHARE-SUM must survive the credit", row.flags.any { it.ruleId == "FIN-SHARE-SUM" })
        assertEquals(1, summary.flaggedCount)
    }

    @Test
    fun creditIsCappedAtShareAndUpperCapForEveryRow() {
        val lines = listOf(
            line(id = "A", share = 6000),
            line(id = "B", share = 100)
        )
        for (upper in listOf(0L, 50L, 100L, 6000L, 99999L)) {
            val summary = buildWaterfall(lines, 0L..upper)
            summary.rows.forEach { row ->
                assertTrue(row.creditCents <= minOf(row.line.patientShareCents, upper))
                assertTrue(row.adjustedPatientShareCents >= 0)
            }
            assertEquals(
                "credit must reconcile the totals at upper=$upper",
                summary.rawPatientShareCents - summary.creditCents,
                summary.adjustedPatientShareCents
            )
        }
    }

    @Test
    fun sb88ExcludesFederalProgramsAndUnknownPlans() {
        for (plan in listOf(PaPlanType.ERISA, PaPlanType.MEDICARE, PaPlanType.MEDICAID, PaPlanType.UNKNOWN)) {
            assertFalse(
                "$plan must be out of scope",
                sb88Applies(
                    line(
                        date = "2026-01-01",
                        category = PaClaimCategory.BREAST_DIAGNOSTIC,
                        plan = plan
                    )
                )
            )
        }
        assertTrue(
            sb88Applies(
                line(
                    date = "2026-01-01",
                    category = PaClaimCategory.BREAST_DIAGNOSTIC,
                    plan = PaPlanType.COMMERCIAL
                )
            )
        )
    }

    @Test
    fun sb88RejectsNonIsoDateStringsAtConstruction() {
        for (bad in listOf("2025-06-13T00:00:00Z", "06/13/2025", "2025-6-13", "")) {
            try {
                PaClaimLine(
                    claimId = "CLM-BAD-DATE",
                    serviceDateIso = bad,
                    category = PaClaimCategory.BREAST_DIAGNOSTIC,
                    planType = PaPlanType.COMMERCIAL,
                    billedCents = 10000,
                    allowedCents = 8000,
                    insurerPaidCents = 6000,
                    patientShareCents = 2000
                )
                fail("expected IllegalArgumentException for date '$bad'")
            } catch (expected: IllegalArgumentException) {
                // expected: strict ISO validation happens before any comparison
            }
        }
    }

    @Test
    fun negativeAmountsAreRejectedBeforeAnyDelta() {
        try {
            line(billed = -1)
            fail("expected IllegalArgumentException")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            line(share = -100)
            fail("expected IllegalArgumentException")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun sb88AndShareVarianceCanBothSurfaceOnTheSameLine() {
        val row = buildWaterfall(
            listOf(line(category = PaClaimCategory.BREAST_DIAGNOSTIC, allowed = 80000, paid = 60000, share = 25000)),
            0L..0L
        ).rows.single()

        assertTrue(row.flags.any { it.ruleId == "SB88-BREAST-SHARE" })
        assertTrue(row.flags.any { it.ruleId == "SHARE-OVER" })
    }

    @Test
    fun rowAndSummaryAdjustedShareInvariantsHold() {
        val lines = listOf(
            line(id = "A", share = 6000),
            line(id = "B", share = 1500),
            line(id = "C", category = PaClaimCategory.BREAST_DIAGNOSTIC, share = 2500)
        )
        val summary = buildWaterfall(lines, 0L..2000L)

        summary.rows.forEach { row ->
            assertEquals(row.line.patientShareCents - row.creditCents, row.adjustedPatientShareCents)
        }
        assertEquals(
            summary.rows.sumOf { it.adjustedPatientShareCents },
            summary.adjustedPatientShareCents
        )
    }

    @Test
    fun sb88ViolationLinesReceiveNoModeledCredit() {
        val row = buildWaterfall(
            listOf(line(category = PaClaimCategory.BREAST_DIAGNOSTIC, share = 6000)),
            0L..10000L
        ).rows.single()

        assertEquals(0L, row.creditCents)
        assertEquals(6000L, row.adjustedPatientShareCents)
        assertTrue(row.flags.any { it.ruleId == "SB88-BREAST-SHARE" })
        assertTrue(row.flags.any { it.ruleId == "SHARE-OVER" })
    }

    @Test
    fun invertedCreditRangeIsNormalizedBeforeClamping() {
        val subject = line(share = 6000)
        val inverted = buildWaterfall(listOf(subject), 5000L..1000L).rows.single()
        val normalized = buildWaterfall(listOf(subject), 5000L..5000L).rows.single()

        assertEquals(5000L, inverted.creditCents)
        assertEquals(normalized.creditCents, inverted.creditCents)
        assertEquals(normalized.adjustedPatientShareCents, inverted.adjustedPatientShareCents)
    }
}
