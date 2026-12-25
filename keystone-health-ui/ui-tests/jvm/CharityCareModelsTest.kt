package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.math.BigDecimal

class CharityCareModelsTest {

    private fun incomeAtFplPct(pct: Int, householdSize: Int = 1): Long =
        fplGuidelineCents(householdSize) * pct / 100

    @Test
    fun householdSizeRangeIsValidated() {
        try {
            CharityScreenerInput(householdSize = 0, annualIncomeCents = 0L)
            throw AssertionError("Expected IllegalArgumentException for householdSize=0")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
        try {
            CharityScreenerInput(householdSize = 13, annualIncomeCents = 0L)
            throw AssertionError("Expected IllegalArgumentException for householdSize=13")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun incomeRangeIsValidated() {
        try {
            CharityScreenerInput(householdSize = 1, annualIncomeCents = -1L)
            throw AssertionError("Expected IllegalArgumentException for negative income")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun nonprofitHospitalZeroIncomeFullyFree() {
        val result = assessCharityCare(
            CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.NONPROFIT_501C3)
        )
        assertEquals(BigDecimal("0.00"), result.fplPct)
        assertEquals(CharityEligibility.LIKELY_ELIGIBLE, result.eligibility)
        assertEquals(100, result.discountBandPct)
    }

    @Test
    fun nonprofitHospital250pcFplSlidingScale() {
        val result = assessCharityCare(
            CharityScreenerInput(
                householdSize = 1,
                annualIncomeCents = incomeAtFplPct(250),
                hospitalType = HospitalType.NONPROFIT_501C3
            )
        )
        assertEquals(BigDecimal("250.00"), result.fplPct)
        assertEquals(CharityEligibility.POSSIBLE, result.eligibility)
        assertEquals(75, result.discountBandPct)
    }

    @Test
    fun forProfitHospitalReturnsUnknown() {
        val result = assessCharityCare(
            CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.FOR_PROFIT)
        )
        assertEquals(CharityEligibility.UNKNOWN, result.eligibility)
        assertEquals(0, result.discountBandPct)
        assertFalse(result.ecaRisk)
    }

    @Test
    fun zeroIncomeLargeHouseholdStaysAtZero() {
        val result = assessCharityCare(
            CharityScreenerInput(householdSize = 8, annualIncomeCents = 0L, hospitalType = HospitalType.NONPROFIT_501C3)
        )
        assertEquals(BigDecimal("0.00"), result.fplPct)
        assertEquals(CharityEligibility.LIKELY_ELIGIBLE, result.eligibility)
    }

    @Test
    fun deterministicOutputOrdering() {
        val input = CharityScreenerInput(householdSize = 3, annualIncomeCents = 1_500L, hospitalType = HospitalType.NONPROFIT_501C3)
        assertEquals(assessCharityCare(input), assessCharityCare(input))
    }

    @Test
    fun eligibilityBoundariesByFpl() {
        val under200 = assessCharityCare(
            CharityScreenerInput(1, incomeAtFplPct(199), HospitalType.NONPROFIT_501C3)
        )
        assertEquals(CharityEligibility.LIKELY_ELIGIBLE, under200.eligibility)
        assertEquals(100, under200.discountBandPct)

        val between200And300 = assessCharityCare(
            CharityScreenerInput(1, incomeAtFplPct(250), HospitalType.NONPROFIT_501C3)
        )
        assertEquals(CharityEligibility.POSSIBLE, between200And300.eligibility)
        assertEquals(75, between200And300.discountBandPct)

        val between300And400 = assessCharityCare(
            CharityScreenerInput(1, incomeAtFplPct(350), HospitalType.NONPROFIT_501C3)
        )
        assertEquals(CharityEligibility.POSSIBLE, between300And400.eligibility)
        assertEquals(50, between300And400.discountBandPct)

        val over400 = assessCharityCare(
            CharityScreenerInput(1, incomeAtFplPct(401), HospitalType.NONPROFIT_501C3)
        )
        assertEquals(CharityEligibility.UNLIKELY, over400.eligibility)
        assertEquals(0, over400.discountBandPct)
    }

    @Test
    fun ecaRiskRequiresNonprofitAndPendingCollection() {
        val risky = assessCharityCare(
            CharityScreenerInput(1, 0L, HospitalType.NONPROFIT_501C3, hasPendingCollectionAction = true)
        )
        assertTrue(risky.ecaRisk)
        val noCollection = assessCharityCare(
            CharityScreenerInput(1, 0L, HospitalType.NONPROFIT_501C3, hasPendingCollectionAction = false)
        )
        assertFalse(noCollection.ecaRisk)
    }

    @Test
    fun fapLetterUsesSyntheticCountsOnly() {
        val letter = fapRequestLetter(
            CharityScreenerInput(2, incomeAtFplPct(180, 2), HospitalType.NONPROFIT_501C3),
            V13Language.EN
        )
        assertTrue(letter.contains("501(r)"))
        assertTrue(letter.contains("2"))
    }
}
