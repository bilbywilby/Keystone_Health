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

/**
 * Validated direct-bill intake envelope.
 * Builds fail closed before a line reaches the audit engine.
 */
data class DirectBillIntake(
    val hospitalName: String,
    val serviceDate: String,
    val lines: List<DirectBillLine>,
) {
    init {
        require(hospitalName.isNotBlank()) { "Hospital name is required" }
        require(serviceDate.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$"))) { "Service date must be YYYY-MM-DD" }
        require(lines.isNotEmpty()) { "At least one bill line is required" }
        lines.forEach { line ->
            require(line.lineId.isNotBlank()) { "Line ID is required" }
            require(line.cptCode.isNotBlank()) { "CPT/HCPCS is required" }
            require(line.units >= 1) { "Units must be at least 1" }
            require(line.billedCents >= 0L) { "Billed cents must be non-negative" }
            line.postedPriceCents?.let { require(it >= 0L) { "Posted price cents must be non-negative" } }
            line.stateAverageCents?.let { require(it >= 0L) { "State average cents must be non-negative" } }
        }
    }
}

/**
 * Provenance anchor for a posted-price or state-average benchmark.
 * It is deliberately independent of the UI and of network availability.
 */
data class DirectBillBenchmarkProvenance(
    val sourceName: String,
    val sourceUrl: String,
    val retrievedDateIso: String,
    val effectiveDateIso: String,
    val sha256Hex: String,
)

data class DirectBillEvidenceEnvelope(
    val line: DirectBillLine,
    val result: DirectBillAuditResult,
    val provenance: List<DirectBillBenchmarkProvenance>,
)

/** Fail-closed provenance validation for external benchmark evidence. */
fun DirectBillBenchmarkProvenance.validate(): String? {
    if (sourceName.isBlank()) return "Source name is required"
    if (!sourceUrl.startsWith("https://")) return "Benchmark source must use HTTPS"
    if (!retrievedDateIso.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$"))) return "Retrieved date must be YYYY-MM-DD"
    if (!effectiveDateIso.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$"))) return "Effective date must be YYYY-MM-DD"
    if (!sha256Hex.matches(Regex("^[0-9a-fA-F]{64}$"))) return "Source digest must be 64 hex characters"
    return null
}
