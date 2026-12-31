package com.antigem.directbill

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DirectBillEngineTest {

    @Test
    fun tenPercentOverPostedPrice_isComparisonReady() {
        val line = DirectBillLine(
            lineId = "L1",
            cptCode = "99213",
            description = "Office visit",
            units = 1,
            billedCents = 11000L,
            postedPriceCents = 10000L,
            stateAverageCents = 9500L,
        )
        val result = DirectBillEngine.audit(listOf(line), listOf(9000L, 9500L, 10000L, 10500L))
        assertEquals(11000L, result.billedCents)
        assertEquals(9500L, result.benchmarkCents)
        assertEquals(1, result.lineResults.size)
    }

    @Test
    fun missingBenchmarks_neverAutomaticallyFlags() {
        val line = DirectBillLine("L1", "99213", "Visit", 1, 50000L, null, null)
        val result = DirectBillEngine.audit(listOf(line), emptyList())
        assertFalse(result.lineResults[0].isFlagged)
        assertEquals(0, result.flaggedLines)
    }

    @Test
    fun centsMustBeNonNegative() {
        try {
            DirectBillEngine.audit(
                listOf(DirectBillLine("L1", "99213", "Visit", 1, -1L, 1000L, 1000L))
            )
            throw AssertionError("Expected negative cents rejection")
        } catch (_: IllegalArgumentException) {
            // fail-closed
        }
    }

    @Test
    fun duplicateReplayWouldBeIdempotentAtPayloadLayer() {
        val line = DirectBillLine("L1", "99213", "Visit", 1, 10000L, 9000L, 9000L)
        val first = DirectBillEngine.audit(listOf(line), listOf(9000L, 9000L, 9000L))
        val replay = DirectBillEngine.audit(listOf(line), listOf(9000L, 9000L, 9000L))
        assertEquals(first.billedCents, replay.billedCents)
        assertEquals(first.lineResults.size, replay.lineResults.size)
    }
}
