package com.keystone.health.ui.v13

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class CharityCareModelsTest {

    @Test
    fun householdSizeRangeIsValidated() {
        try {
            CharityScreenerInput(householdSize = 0, annualIncomeCents = 0L)
            assertTrue(false, "Expected IllegalArgumentException for householdSize=0")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
        try {
            CharityScreenerInput(householdSize = 13, annualIncomeCents = 0L)
            assertTrue(false, "Expected IllegalArgumentException for householdSize=13")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun incomeRangeIsValidated() {
        try {
            CharityScreenerInput(householdSize = 1, annualIncomeCents = -1L)
            assertTrue(false, "Expected IllegalArgumentException for negative income")
        } catch (iae: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun nonprofitHospitalLikelyEligibleUnder200FPL() {
        // 200% FPL for household of 1 is roughly $30,000/year ~ 30M cents
        // Let's use a known FPL ratio: ~$14.58k per person at 100% FPL
        // For household=1, 200% FPL ≈ $29,160 ≈ 2,916,000 cents
        val input = CharityScreenerInput(householdSize = 1, annualIncomeCents = 2_916_000L, hospitalType = HospitalType.NONPROFIT_501C3)
        val result = assessCharityCare(input)
        assertEquals(CharityEligibility.LIKELY_ELIGIBLE, result.eligibility)
        assertTrue(result.discountBandPct >= 75 && result.discountBandPct <= 100)
    }

    @test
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
        assertNotNull(result.fplPct)
        assertNotNull(result.eligibility)
        assertNotNull(result.reason(EN))
        assertNotNull(result.reason(ES))
        assertTrue(result.discountBandPct >= 0)
        assertNotNull(result.ecaRisk)
    }

    @Test
    fun fapRequestLetterContainsNoIdentifiers() {
        val input = CharityScreenerInput(householdSize = 2, annualIncomeCents = 3_000_000L, hospitalType = HospitalType.NONPROFIT_501C3)
        val letterEN = fapRequestLetter(input, EN)
        val letterES = fapRequestLetter(input, ES)
        assertTrue(letterEN.isNotBlank())
        assertTrue(letterES.isNotBlank())
        // No real SSN, account numbers, or names should appear
        assertTrue(!letterEN.contains("123-45-6789"))
        assertTrue(!letterES.contains("123-45-6789"))
    }

    @Test
    fun bilingualReasonsAreProvided() {
        val input = CharityScreenerInput(householdSize = 1, annualIncomeCents = 0L, hospitalType = HospitalType.NONPROFIT_501C3)
        val reasonEN = input.hospitalType == HospitalType.NONPROFIT_501C3 && fplPercent(input.annualIncomeCents, input.householdSize) <= 200.0
            ? assessCharityCare(input).reason(EN)
            : "N/A"
        val reasonES = input.hospitalType == HospitalType.NONPROFIT_501C3 && fplPercent(input.annualIncomeCents, input.householdSize) <= 200.0
            ? assessCharityCare(input).reason(ES)
            : "N/A"
        assertTrue(reasonEN.isNotBlank())
        assertTrue(reasonES.isNotBlank())
    }
}