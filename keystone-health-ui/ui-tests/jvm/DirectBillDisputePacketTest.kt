package com.antigem.directbill

import org.junit.Assert.assertTrue
import org.junit.Test

class DirectBillDisputePacketTest {
    @Test
    fun packetIncludesEvidenceAndMissingBenchmarkState() {
        val summary = DirectBillAuditSummary(
            billedCents = 50000,
            benchmarkCents = 0,
            overageCents = 50000,
            flaggedLines = 0,
            lineResults = listOf(
                DirectBillAuditResult(
                    lineId = "L1",
                    billedCents = 50000,
                    comparisonCents = 0,
                    overageCents = 50000,
                    overagePercentCents = 0,
                    isFlagged = false,
                    consensusCount = 0,
                    methods = emptyList(),
                    benchmarkStatus = DirectBillBenchmarkStatus.MISSING_BENCHMARK,
                )
            )
        )
        val packet = DirectBillDisputePacket.markdown("Hospital A", "2026-12-31", summary)
        val text = packet.toString(Charsets.UTF_8)
        assertTrue(text.contains("MISSING_BENCHMARK"))
        assertTrue(text.contains("audit aid, not a legal determination"))
        assertTrue(text.contains("Line L1"))
    }
}
