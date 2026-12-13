package com.keystone.health

import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class GfeThresholdTest {

    @Test
    fun exactFourHundredIsEligible() {
        val verdict = GfeThreshold.evaluate(BigDecimal("1200.00"), BigDecimal("1600.00"))
        assertEquals(GfeStatus.PPDR_ELIGIBLE_OVER_400, verdict.status)
        assertEquals(BigDecimal("400.00"), verdict.variance)
    }

    @Test
    fun threeNinetyNineNinetyNineIsUnderThreshold() {
        val verdict = GfeThreshold.evaluate(BigDecimal("1200.00"), BigDecimal("1599.99"))
        assertEquals(GfeStatus.VARIANCE_UNDER_400_THRESHOLD, verdict.status)
        assertEquals(BigDecimal("399.99"), verdict.variance)
    }

    @Test
    fun billBelowEstimateIsNotAVariance() {
        val verdict = GfeThreshold.evaluate(BigDecimal("1200.00"), BigDecimal("900.00"))
        assertEquals(GfeStatus.AT_OR_BELOW_GFE, verdict.status)
        assertEquals(BigDecimal("-300.00"), verdict.variance)
    }

    @Test
    fun amountsQuantizeHalfUpToCents() {
        val verdict = GfeThreshold.evaluate(BigDecimal("1200.005"), BigDecimal("1600.004"))
        assertEquals(BigDecimal("1200.01"), verdict.gfeTotal)
        assertEquals(BigDecimal("1600.00"), verdict.billedTotal)
        assertEquals(BigDecimal("399.99"), verdict.variance)
    }

    @Test
    fun negativeAmountsAreRejected() {
        assertThrows(IllegalArgumentException::class.java) {
            GfeThreshold.evaluate(BigDecimal("-1.00"), BigDecimal("100.00"))
        }
        assertThrows(IllegalArgumentException::class.java) {
            GfeThreshold.evaluate(BigDecimal("100.00"), BigDecimal("-1.00"))
        }
    }

    @Test
    fun zeroEstimateStillEvaluates() {
        val verdict = GfeThreshold.evaluate(BigDecimal.ZERO, BigDecimal("400.00"))
        assertEquals(GfeStatus.PPDR_ELIGIBLE_OVER_400, verdict.status)
    }

    @Test
    fun reasoningShowsEveryStep() {
        val reasoning = GfeThreshold.reasoning(
            GfeThreshold.evaluate(BigDecimal("1200.00"), BigDecimal("1600.00"))
        )
        assertTrue(reasoning.contains("1600.00 - 1200.00 = 400.00"))
        assertTrue(reasoning.contains("threshold = 400.00"))
        assertTrue(reasoning.contains("PPDR_ELIGIBLE_OVER_400"))
    }
}
