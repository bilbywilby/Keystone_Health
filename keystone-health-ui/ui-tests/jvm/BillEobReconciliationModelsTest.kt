package com.keystone.health.ui.v13

// JVM unit tests for the bill <-> EOB reconciliation models.
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BillEobReconciliationModelsTest {

    private val bill = listOf(
        BillLine("B-1", "2026-11-04", "99214", "Visit", 24500),
        BillLine("B-2", "2026-11-04", "93000", "ECG", 8000),
        BillLine("B-3", "2026-12-02", "99213", "No EOB", 15000)
    )

    private val eob = listOf(
        EobLine("E-1", "2026-11-04", "99214", 24500, 13200, 10000, 3200),
        EobLine("E-2", "2026-11-04", "93000", 8000, 4200, 3000, 1400),
        EobLine("E-3", "2026-09-15", "99213", 15000, 9000, 7000, 2000)
    )

    @Test
    fun pairsMatchOnDateCodeAndBilled() {
        val result = reconcileBillAndEob(bill, eob)

        assertEquals(2, result.pairs.size)
        assertEquals(listOf("B-3"), result.unmatchedBill.map { it.lineId })
        assertEquals(listOf("E-3"), result.unmatchedEob.map { it.lineId })
        assertEquals(1, result.discrepancyCount)
    }

    @Test
    fun totalsOnlyCountMatchedPairs() {
        val result = reconcileBillAndEob(bill, eob)

        assertEquals(32500L, result.totalBilledCents)
        assertEquals(17400L, result.totalAllowedCents)
        assertEquals(13000L, result.totalPaidCents)
        assertEquals(4600L, result.totalPatientShareCents)
    }

    @Test
    fun flagsShareMismatchAndOverAllowed() {
        val result = reconcileBillAndEob(
            listOf(BillLine("B", "2026-01-01", "X", "x", 1000)),
            listOf(EobLine("E", "2026-01-01", "X", 1000, 800, 600, 300))
        )
        val pair = result.pairs.single()

        assertTrue(pair.flags.any { it.startsWith("SHARE-MISMATCH") })
        assertTrue(pair.flags.any { it.startsWith("SHARE-OVER-ALLOWED") })
        assertEquals(200L, pair.billedVsAllowedCents)
        assertEquals(100L, pair.shareVarianceCents)
    }

    @Test
    fun flagsAllowedAboveBilled() {
        val result = reconcileBillAndEob(
            listOf(BillLine("B", "2026-01-01", "X", "x", 1000)),
            listOf(EobLine("E", "2026-01-01", "X", 1000, 1200, 1000, 200))
        )
        assertTrue(result.pairs.single().flags.any { it.startsWith("FIN-INVARIANT") })
    }

    @Test
    fun duplicateEobLinesAreConsumedOnce() {
        val result = reconcileBillAndEob(
            listOf(
                BillLine("B1", "2026-01-01", "X", "x", 1000),
                BillLine("B2", "2026-01-01", "X", "x", 1000)
            ),
            listOf(EobLine("E1", "2026-01-01", "X", 1000, 800, 600, 200))
        )
        assertEquals(1, result.pairs.size)
        assertEquals(1, result.unmatchedBill.size)
    }

    @Test
    fun emptyInputsProduceAnEmptyResult() {
        val result = reconcileBillAndEob(emptyList(), emptyList())

        assertTrue(result.pairs.isEmpty())
        assertTrue(result.unmatchedBill.isEmpty())
        assertTrue(result.unmatchedEob.isEmpty())
        assertEquals(0L, result.totalBilledCents)
        assertEquals(0, result.discrepancyCount)
    }

    @Test
    fun netPatientDeltaSumsBilledMinusEobShare() {
        val result = reconcileBillAndEob(bill, eob)
        // pair 1: 24500 - 3200 = 21300; pair 2: 8000 - 1400 = 6600
        assertEquals(27900L, result.netPatientDeltaCents)
    }

    @Test
    fun sameDateAndCodeWithDifferentBilledStaysUnmatched() {
        val result = reconcileBillAndEob(
            listOf(BillLine("B", "2026-01-01", "X", "x", 1000)),
            listOf(EobLine("E", "2026-01-01", "X", 900, 700, 500, 200))
        )

        assertTrue("a different billed amount must not be forced into a pair", result.pairs.isEmpty())
        assertEquals(1, result.unmatchedBill.size)
        assertEquals(1, result.unmatchedEob.size)
    }
}
