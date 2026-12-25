package com.keystone.health.ui.v13

// JUnit 4 boundary matrix for the Pennie simulator, adapted to the actual
// PennieSimulatorInput / PennieSimulatorResult API.
//
// Deliberate deviation from the proposed matrix:
//  * FPL-01/FPL-04: exactly 400% FPL has NO repayment cap. 26 U.S.C.
//    36B(c)(1)(A) requires household income to be *less than* 400% of the
//    poverty line, and the reconciliation caps in 36B(f)(2)(B) apply below
//    that line. The display still rounds to 400.00% and applicable % is 9.5%.
//  * VAL-02: oopMax below the remaining deductible is accepted and capped,
//    not rejected: both are independent Slider values, so throwing would
//    crash the UI on a reachable combination.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PennieSimulatorModelsBoundaryTest {

    private fun input(
        householdSize: Int = 1,
        annualIncomeCents: Long = 35_000_00L,
        unreportedIncomeCents: Long = 0L,
        benchmarkPremiumCents: Long = 600_00L,
        enrolledPremiumCents: Long = 600_00L,
        advanceCreditCents: Long = 400_00L,
        deductibleCents: Long = 1_500_00L,
        copayCents: Long = 40_00L,
        coinsurancePercent: Int = 20,
        serviceCostCents: Long = 2_000_00L,
        oopMaxCents: Long = 8_000_00L
    ) = PennieSimulatorInput(
        householdSize = householdSize,
        annualIncomeCents = annualIncomeCents,
        unreportedIncomeCents = unreportedIncomeCents,
        benchmarkPremiumCents = benchmarkPremiumCents,
        enrolledPremiumCents = enrolledPremiumCents,
        advanceCreditReceivedCents = advanceCreditCents,
        deductibleRemainingCents = deductibleCents,
        copayCents = copayCents,
        coinsurancePct = coinsurancePercent,
        serviceCostCents = serviceCostCents,
        outOfPocketMaxCents = oopMaxCents
    )

    private fun evaluate(value: PennieSimulatorInput) = simulatePennie(value)

    // ---- PRM: premium clamps ----

    @Test
    fun prm01_zeroPremiumsYieldZeroCredit() {
        val result = evaluate(
            input(benchmarkPremiumCents = 0L, enrolledPremiumCents = 0L, advanceCreditCents = 0L)
        )
        assertEquals(0L, result.computedAptcCents)
        assertEquals(0L, result.reconciliationCents)
    }

    @Test
    fun prm02_enrolledZeroClampsCreditToZero() {
        val result = evaluate(
            input(benchmarkPremiumCents = 600_00L, enrolledPremiumCents = 0L, advanceCreditCents = 0L)
        )
        assertEquals(0L, result.computedAptcCents)
    }

    @Test
    fun prm03_contributionAboveBenchmarkFloorsCreditAtZero() {
        val result = evaluate(
            input(
                annualIncomeCents = 20_000_00L,
                benchmarkPremiumCents = 100_00L,
                enrolledPremiumCents = 500_00L
            )
        )
        assertEquals(0L, result.computedAptcCents)
    }

    // ---- FPL: the 400% cliff ----

    @Test
    fun fpl01_exact400PercentStillDisplays400ButHasNoCap() {
        val cliffIncome = fplGuidelineCents(1) * 4
        val result = evaluate(input(annualIncomeCents = cliffIncome))

        assertEquals(java.math.BigDecimal("400.00"), result.fplPct)
        assertEquals(java.math.BigDecimal("9.5000"), result.applicablePct)
        assertNull(
            "36B(c)(1)(A) requires income below 400%: exactly 400% has no cap",
            result.repaymentCapCents
        )
    }

    @Test
    fun fpl02_oneCentOver400PercentDropsTheCap() {
        val result = evaluate(
            input(annualIncomeCents = fplGuidelineCents(1) * 4 + 1, advanceCreditCents = 500_00L)
        )
        assertNull(result.repaymentCapCents)
        assertEquals(result.reconciliationCents, result.cappedReconciliationCents)
    }

    @Test
    fun fpl03_unreportedIncomePushesOverTheCliff() {
        val result = evaluate(
            input(
                annualIncomeCents = 50_000_00L,
                unreportedIncomeCents = 13_000_00L,
                advanceCreditCents = 500_00L,
                benchmarkPremiumCents = 600_00L,
                enrolledPremiumCents = 600_00L
            )
        )
        assertNull(result.repaymentCapCents)
        assertTrue(result.reconciliationCents > 0L)
        assertEquals(result.reconciliationCents, result.cappedReconciliationCents)
    }

    @Test
    fun fpl04_householdGuidelineScalesExactly() {
        val guideline = fplGuidelineCents(4)
        assertEquals(15_650_00L + 3 * 5_500_00L, guideline)

        val result = evaluate(input(householdSize = 4, annualIncomeCents = guideline * 4))
        assertEquals(java.math.BigDecimal("400.00"), result.fplPct)
        assertNull(result.repaymentCapCents)
    }

    // ---- CAP: repayment cap ----

    @Test
    fun cap01_repaymentIsClampedToTheBandCap() {
        val result = evaluate(
            input(
                annualIncomeCents = 30_000_00L,
                benchmarkPremiumCents = 1_000_00L,
                enrolledPremiumCents = 1_000_00L,
                advanceCreditCents = 9_999_00L
            )
        )
        val cap = result.repaymentCapCents
        assertNotNull(cap)
        assertTrue(result.reconciliationCents > cap!!)
        assertEquals(cap, result.cappedReconciliationCents)
    }

    @Test
    fun cap02_smallRepaymentIsNotInflatedToTheCap() {
        val result = evaluate(input(advanceCreditCents = 50_000L))
        val cap = result.repaymentCapCents
        assertNotNull(cap)
        assertTrue(result.reconciliationCents in 1..cap!!)
        assertEquals(result.reconciliationCents, result.cappedReconciliationCents)
    }

    @Test
    fun cap03_refundIsNeverCapped() {
        val result = evaluate(
            input(
                benchmarkPremiumCents = 720_000L,
                enrolledPremiumCents = 600_000L,
                advanceCreditCents = 0L
            )
        )
        assertTrue(result.reconciliationCents < 0L)
        assertEquals(result.reconciliationCents, result.cappedReconciliationCents)
    }

    @Test
    fun cap04_breakEvenReconcilesToZero() {
        val baseline = evaluate(input())
        val result = evaluate(input(advanceCreditCents = baseline.computedAptcCents))
        assertEquals(0L, result.reconciliationCents)
        assertEquals(0L, result.cappedReconciliationCents)
    }

    // ---- OOP: waterfall ----

    @Test
    fun oop01_zeroServiceCostChargesNothing() {
        val result = evaluate(
            input(serviceCostCents = 0L, deductibleCents = 1_500_00L, copayCents = 50_00L)
        )
        assertEquals(0L, result.deductibleAppliedCents)
        assertEquals(0L, result.coinsuranceCents)
        assertEquals(0L, result.outOfPocketCents)
    }

    @Test
    fun oop02_deductibleCeilingFloorsCoinsuranceAtZero() {
        val result = evaluate(
            input(deductibleCents = 1_500_00L, serviceCostCents = 500_00L, copayCents = 0L)
        )
        assertEquals(500_00L, result.deductibleAppliedCents)
        assertEquals(0L, result.coinsuranceCents)
        assertEquals(500_00L, result.outOfPocketCents)
    }

    @Test
    fun oop03_coinsuranceRoundsHalfUpToExactCent() {
        // Remaining after deductible = 3 cents; 3 * 17% = 0.51 -> HALF_UP = 1.
        val result = evaluate(
            input(
                deductibleCents = 1_000_00L,
                serviceCostCents = 1_000_03L,
                coinsurancePercent = 17,
                copayCents = 0L
            )
        )
        assertEquals(1L, result.coinsuranceCents)
        assertEquals(1_000_01L, result.outOfPocketCents)
    }

    @Test
    fun oop04_exactOopMaxBoundaryIsUnchanged() {
        val result = evaluate(
            input(
                deductibleCents = 100_000L,
                serviceCostCents = 100_000L,
                coinsurancePercent = 20,
                copayCents = 0L,
                oopMaxCents = 100_000L
            )
        )
        assertEquals(100_000L, result.outOfPocketCents)
    }

    @Test
    fun oop05_totalIsClampedAtOopMax() {
        val result = evaluate(
            input(
                deductibleCents = 2_000_00L,
                serviceCostCents = 50_000_00L,
                coinsurancePercent = 30,
                copayCents = 100_00L,
                oopMaxCents = 5_000_00L
            )
        )
        assertEquals(5_000_00L, result.outOfPocketCents)
    }

    @Test
    fun oop06_oopMaxBelowDeductibleIsCappedNotRejected() {
        val result = evaluate(
            input(
                deductibleCents = 5_000_00L,
                serviceCostCents = 6_000_00L,
                oopMaxCents = 3_000_00L
            )
        )
        assertEquals(5_000_00L, result.deductibleAppliedCents)
        assertEquals(3_000_00L, result.outOfPocketCents)
    }

    // ---- VAL: validation ----

    @Test(expected = IllegalArgumentException::class)
    fun val01_zeroHouseholdSizeThrows() {
        evaluate(input(householdSize = 0))
    }

    @Test(expected = IllegalArgumentException::class)
    fun val01b_coinsuranceAbove100Throws() {
        evaluate(input(coinsurancePercent = 101))
    }

    @Test(expected = IllegalArgumentException::class)
    fun val01c_negativeMoneyThrows() {
        evaluate(input(annualIncomeCents = -1L))
    }
}
