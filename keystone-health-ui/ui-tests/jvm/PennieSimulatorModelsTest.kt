package com.keystone.health.ui.v13

// JVM unit tests for the Cost & Pennie simulator models.
// Pure Kotlin/JDK - no Android, no network.

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class PennieSimulatorModelsTest {

    private fun input(
        householdSize: Int = 1,
        income: Long = 3_500_000L,
        unreported: Long = 0L,
        benchmark: Long = 720_000L,
        enrolled: Long = 600_000L,
        advance: Long = 400_000L,
        deductible: Long = 150_000L,
        copay: Long = 4_000L,
        coinsurance: Int = 20,
        serviceCost: Long = 200_000L,
        oopMax: Long = 600_000L
    ) = PennieSimulatorInput(
        householdSize = householdSize,
        annualIncomeCents = income,
        unreportedIncomeCents = unreported,
        benchmarkPremiumCents = benchmark,
        enrolledPremiumCents = enrolled,
        advanceCreditReceivedCents = advance,
        deductibleRemainingCents = deductible,
        copayCents = copay,
        coinsurancePct = coinsurance,
        serviceCostCents = serviceCost,
        outOfPocketMaxCents = oopMax
    )

    @Test
    fun povertyGuidelineIsBasePlusPerPerson() {
        assertEquals(1_565_000L, fplGuidelineCents(1))
        assertEquals(3_215_000L, fplGuidelineCents(4))
    }

    @Test
    fun applicablePercentageHitsTheBreakpoints() {
        assertEquals(BigDecimal("0.0000"), applicablePercentage(BigDecimal("100")))
        assertEquals(BigDecimal("2.0000"), applicablePercentage(BigDecimal("150")))
        assertEquals(BigDecimal("4.0000"), applicablePercentage(BigDecimal("200")))
        assertEquals(BigDecimal("6.3000"), applicablePercentage(BigDecimal("250")))
        assertEquals(BigDecimal("8.0500"), applicablePercentage(BigDecimal("300")))
        assertEquals(BigDecimal("9.5000"), applicablePercentage(BigDecimal("400")))
        assertEquals(BigDecimal("9.5000"), applicablePercentage(BigDecimal("650")))
    }

    @Test
    fun repaymentCapsFollowTheFplBandAndHouseholdSize() {
        assertEquals(37_500L, repaymentCapCents(2_347_500L, 1))   // ~150% FPL
        assertEquals(75_000L, repaymentCapCents(3_997_500L, 3))   // ~150% FPL, family
        assertEquals(97_500L, repaymentCapCents(3_912_500L, 1))   // ~250% FPL
        assertEquals(195_000L, repaymentCapCents(5_287_500L, 2))  // ~250% FPL, family
        assertEquals(157_500L, repaymentCapCents(5_477_500L, 1))  // ~350% FPL
        assertNull(repaymentCapCents(7_042_500L, 1))              // ~450% FPL
    }

    @Test
    fun repaymentCapCliffComparesExactCentsNotTheRoundedPercent() {
        val cliff = fplGuidelineCents(1) * 4  // exactly 400% FPL

        // One cent below the cliff rounds to 400.00% for display, but the exact
        // comparison still grants the 300-400% cap.
        assertEquals(BigDecimal("400.00"), fplPercent(cliff - 1, 1))
        assertEquals(157_500L, repaymentCapCents(cliff - 1, 1))

        // Exactly 400% FPL: no cap (income must be *less than* 400%).
        assertNull(repaymentCapCents(cliff, 1))
        assertNull(repaymentCapCents(cliff + 1, 1))
    }

    @Test
    fun fplPercentHandlesZeroIncome() {
        assertEquals(BigDecimal("0.00"), fplPercent(0L, 1))
        assertEquals(BigDecimal("223.64"), fplPercent(3_500_000L, 1))
    }

    @Test
    fun simulatorComputesTheExactWaterfall() {
        val result = simulatePennie(input())

        assertEquals(3_500_000L, result.householdIncomeCents)
        assertEquals(BigDecimal("223.64"), result.fplPct)
        assertEquals(BigDecimal("5.0874"), result.applicablePct)
        assertEquals(178_059L, result.expectedContributionCents)
        assertEquals(541_941L, result.computedAptcCents)
        assertEquals(400_000L, result.advanceCreditCents)
        assertEquals(-141_941L, result.reconciliationCents)
        assertEquals(-141_941L, result.cappedReconciliationCents)
        assertEquals(150_000L, result.deductibleAppliedCents)
        assertEquals(10_000L, result.coinsuranceCents)
        assertEquals(164_000L, result.outOfPocketCents)
        assertEquals(22_059L, result.netHouseholdImpactCents)
    }

    @Test
    fun unreportedIncomeReducesTheCreditAndCanTriggerRepayment() {
        val base = simulatePennie(input(unreported = 0L, advance = 700_000L))
        val shifted = simulatePennie(input(unreported = 1_000_000L, advance = 700_000L))

        assertTrue(shifted.fplPct > base.fplPct)
        assertTrue(shifted.computedAptcCents < base.computedAptcCents)
        assertTrue(shifted.reconciliationCents > base.reconciliationCents)
        assertTrue(shifted.flags.any { it.contains("Unreported income") })
    }

    @Test
    fun outOfPocketMaxCapsTheServiceExposure() {
        val result = simulatePennie(
            input(deductible = 900_000L, serviceCost = 2_000_000L, oopMax = 300_000L)
        )
        assertEquals(300_000L, result.outOfPocketCents)
        assertEquals(900_000L, result.deductibleAppliedCents)
    }

    @Test
    fun highIncomeLosesTheRepaymentCap() {
        val result = simulatePennie(input(income = 10_000_000L))
        assertTrue(result.fplPct >= BigDecimal(400))
        assertNull(result.repaymentCapCents)
        assertTrue(result.flags.any { it.contains("no repayment cap") || it.contains("No repayment cap") })
    }

    @Test
    fun invalidInputIsRejected() {
        try {
            input(householdSize = 0)
            fail("expected IllegalArgumentException for householdSize 0")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            input(coinsurance = 101)
            fail("expected IllegalArgumentException for coinsurance 101")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            input(income = -1L)
            fail("expected IllegalArgumentException for negative income")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun reconciliationSignMeansRepayWhenPositiveAndCreditWhenNegative() {
        // Advance below the computed credit: the household is owed more.
        val owed = simulatePennie(input(advance = 400_000L))
        assertTrue(owed.reconciliationCents < 0)
        assertTrue(owed.cappedReconciliationCents < 0)

        // Advance above the computed credit: the household repays.
        val repay = simulatePennie(input(advance = 700_000L))
        assertTrue(repay.reconciliationCents > 0)
        assertTrue(repay.cappedReconciliationCents > 0)
    }

    @Test
    fun fplCliffUsesReportedPlusUnreportedIncome() {
        val below = simulatePennie(input(income = 6_000_000L, unreported = 0L))
        val above = simulatePennie(input(income = 6_000_000L, unreported = 300_000L))

        assertTrue(below.fplPct < BigDecimal(400))
        assertTrue(above.fplPct >= BigDecimal(400))
        assertEquals(157_500L, below.repaymentCapCents)
        assertNull(above.repaymentCapCents)
    }

    @Test
    fun percentagesKeepExplicitScale() {
        val result = simulatePennie(input())
        assertEquals(2, result.fplPct.scale())
        assertEquals(4, result.applicablePct.scale())
    }

    @Test
    fun computedCreditClampsAtZeroThenAtTheEnrolledPremium() {
        // Contribution exceeds the benchmark: the credit floors at zero.
        val noCredit = simulatePennie(input(income = 20_000_000L))
        assertEquals(0L, noCredit.computedAptcCents)

        // The enrolled premium is the ceiling even when the benchmark is higher.
        val smallPlan = simulatePennie(input(enrolled = 100_000L))
        assertEquals(100_000L, smallPlan.computedAptcCents)
    }

    @Test
    fun zeroOutOfPocketMaxMeansNoCap() {
        val uncapped = simulatePennie(
            input(deductible = 900_000L, serviceCost = 2_000_000L, oopMax = 0L)
        )
        assertEquals(1_124_000L, uncapped.outOfPocketCents)
    }

    @Test
    fun copayIsNotChargedWithoutAService() {
        val noService = simulatePennie(input(copay = 4_000L, serviceCost = 0L))
        assertEquals(0L, noService.outOfPocketCents)
        assertEquals(0L, noService.deductibleAppliedCents)
        assertEquals(0L, noService.coinsuranceCents)
    }

    @Test
    fun netImpactIsTheSignedSumOfReconciliationAndOutOfPocket() {
        listOf(input(advance = 400_000L), input(advance = 700_000L)).forEach { case ->
            val result = simulatePennie(case)
            assertEquals(
                result.cappedReconciliationCents + result.outOfPocketCents,
                result.netHouseholdImpactCents
            )
        }
    }
}
