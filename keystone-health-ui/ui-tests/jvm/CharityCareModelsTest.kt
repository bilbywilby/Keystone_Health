package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CharityCareModelsTest {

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
    fun nonprofitHospitalLikelyEligibleUnder200FPL() {
        val input = CharityScreenerInput(householdSize = 1, annualIncomeCents = 2_916_000L, hospitalType = HospitalType.NONPROFIT_501C3)
        val result = assessCharityCare(input)
        assertEquals(CharityEligibility.LIKELY_ELIGIBLE, result.eligibility)
        assertTrue(result.discountBandPct >= 75 && result.discountBandPct <= 100)
    }

    @Test
    fun forProfitHospitalReturnsUnknown() {
        val input = CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.FOR_PROFIT)
        val result = assessCharityCare(input)
        assertEquals(CharityEligibility.UNKNOWN, result.eligibility)
        assertEquals(0, result.discountBandPct)
    }

    @Test
    fun governmentHospitalReturnsUnknown() {
        val input = CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.GOVERNMENT)
        val result = assessCharityCare(input)
        assertEquals(CharityEligibility.UNKNOWN, result.eligibility)
        assertEquals(0, result.discountBandPct)
    }

    @Test
    fun charityCareResultHasAllFields() {
        val input = CharityScreenerInput(householdSize = 3, annualIncomeCents = 1_500_000L, hospitalType = HospitalType.NONPROFIT_501C3)
        val result = assessCharityCare(input)
        assertTrue(result.fplPct != null)
        assertTrue(result.eligibility != null)
        assertTrue(result.reason(V13Language.EN) != null)
        assertTrue(result.reason(V13Language.ES) != null)
        assertTrue(result.discountBandPct >= 0)
        assertTrue(result.ecaRisk != null)
    }

    @Test
    fun fapRequestLetterIsNotEmpty() {
        val input = CharityScreenerInput(householdSize = 2, annualIncomeCents = 3_000_000L, hospitalType = HospitalType.NONPROFIT_501C3)
        val letterEN = fapRequestLetter(input, V13Language.EN)
        val letterES = fapRequestLetter(input, V13Language.ES)
        assertTrue(letterEN.length > 0)
        assertTrue(letterES.length > 0)
        // No real SSN, account numbers, or names should appear
        assertTrue(!letterEN.contains("123-45-6789"))
        assertTrue(!letterES.contains("123-45-6789"))
    }

    @Test
    fun reasonsAreProvidedWhenEligible() {
        val input = CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.NONPROFIT_501C3)
        val result = assessCharityCare(input)
        assertTrue(result.reason(V13Language.EN).length > 0)
    }
}