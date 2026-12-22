package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CharityCareModelsTest {

    @Test
    fun householdSizeRangeIsValidated() {
        try {
            CharityCareInput(householdSize = 0, annualIncomeCents = 0L)
            throw AssertionError("Expected IllegalArgumentException for householdSize=0")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
        try {
            CharityCareInput(householdSize = 13, annualIncomeCents = 0L)
            throw AssertionError("Expected IllegalArgumentException for householdSize=13")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun incomeRangeIsValidated() {
        try {
            CharityCareInput(householdSize = 1, annualIncomeCents = -1L)
            throw AssertionError("Expected IllegalArgumentException for negative income")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun nonprofitHospitalZeroIncomeFullyFree() {
        val input = CharityCareInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.NONPROFIT_501R)
        val estimate = evaluateCharityCare(input)
        // 0 income → 0% of FPL
        assertEquals(0, estimate.percentOfFpl)
        assertTrue(estimate.tier == AssistanceTier.LIKELY_FULL_FREE)
        assertTrue(estimate.is501rApplicable)
    }

    @Test
    fun nonprofitHospital250pcFplSlidingScale() {
        // 3,645 dollars / person → 250% of FPL (sliding scale tier)
        val input = CharityCareInput(householdSize = 1, annualIncomeCents = 3_645L, hospitalType = HospitalType.NONPROFIT_501R)
        val estimate = evaluateCharityCare(input)
        assertTrue(estimate.percentOfFpl >= 200 && estimate.percentOfFpl <= 300)
        assertTrue(estimate.tier == AssistanceTier.LIKELY_SLIDING_SCALE)
        assertTrue(estimate.is501rApplicable)
    }

    @Test
    fun forProfitHospitalReturnsNotApplicable() {
        val input = CharityCareInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.FOR_PROFIT)
        val estimate = evaluateCharityCare(input)
        assertFalse(estimate.is501rApplicable)
    }

    @Test
    fun zeroIncomeLargeHouseholdClamped() {
        val input = CharityCareInput(householdSize = 8, annualIncomeCents = 0L, hospitalType = HospitalType.NONPROFIT_501R)
        val estimate = evaluateCharityCare(input)
        assertTrue(estimate.percentOfFpl == 0)
        assertTrue(estimate.tier == AssistanceTier.LIKELY_FULL_FREE)
    }

    @Test
    fun deterministicOutputOrdering() {
        val input = CharityCareInput(householdSize = 3, annualIncomeCents = 1_500L, hospitalType = HospitalType.NONPROFIT_501R)
        val first = evaluateCharityCare(input)
        val second = evaluateCharityCare(input)
        assertEquals(first, second)
    }

    @Test
    fun assistanceTierByFPLBoundary() {
        val under200 = CharityCareInput(householdSize = 1, annualIncomeCents = 2_000L, hospitalType = HospitalType.NONPROFIT_501R)
        assertTrue(evaluateCharityCare(under200).percentOfFpl < 200)

        val over200under300 = CharityCareInput(householdSize = 1, annualIncomeCents = 3_000L, hospitalType = HospitalType.NONPROFIT_501R)
        assertTrue(evaluateCharityCare(over200under300).percentOfFpl >= 200 &&
            evaluateCharityCare(over200under300).percentOfFpl < 300)

        val over300under400 = CharityCareInput(householdSize = 1, annualIncomeCents = 5_000L, hospitalType = HospitalType.NONPROFIT_501R)
        assertTrue(evaluateCharityCare(over300under400).percentOfFpl >= 300 &&
            evaluateCharityCare(over300under400).percentOfFpl < 400)
    }
}