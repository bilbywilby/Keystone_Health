package com.antigem.directbill

import java.math.BigDecimal

/**
 * Direct-patient hospital bill audit model.
 *
 * All monetary values are integer cents. No IEEE-754 floating point is used
 * for financial state or threshold decisions.
 */
data class DirectBillLine(
    val lineId: String,
    val cptCode: String,
    val description: String,
    val units: Int,
    val billedCents: Long,
    val postedPriceCents: Long?,
    val stateAverageCents: Long?,
)

enum class DirectBillBenchmarkStatus {
    VERIFIED,
    MISSING_BENCHMARK,
}

data class DirectBillAuditResult(
    val lineId: String,
    val billedCents: Long,
    val comparisonCents: Long,
    val overageCents: Long,
    val overagePercentCents: Long,
    val isFlagged: Boolean,
    val consensusCount: Int,
    val methods: List<String>,
    val benchmarkStatus: DirectBillBenchmarkStatus,
)

data class DirectBillAuditSummary(
    val billedCents: Long,
    val benchmarkCents: Long,
    val overageCents: Long,
    val flaggedLines: Int,
    val lineResults: List<DirectBillAuditResult>,
)
