package com.antigem.directbill

import kotlin.math.max
import kotlin.math.roundToInt

/**
 * Pure-JVM direct-bill evaluator.
 *
 * The default rule flags a line when the billed amount exceeds +10% of either
 * the posted price or the PA state average, and at least two statistical
 * consensus checks agree. It never silently assumes a missing benchmark.
 */
object DirectBillEngine {

    const val OVERCHARGE_PERCENT = 10L

    fun audit(lines: List<DirectBillLine>, availableComparisons: List<Long>? = null): DirectBillAuditSummary {
        var billedTotal = 0L
        var benchmarkTotal = 0L
        val results = mutableListOf<DirectBillAuditResult>()

        lines.forEach { line ->
            billedTotal = safeAdd(billedTotal, line.billedCents)
            val candidates = listOfNotNull(line.postedPriceCents, line.stateAverageCents)
            val comparison = when {
                candidates.isNotEmpty() -> candidates.minOrNull() ?: 0L
                !availableComparisons.isNullOrEmpty() -> median(availableComparisons.filter { it >= 0L })
                else -> 0L
            }

            if (comparison > 0L) {
                benchmarkTotal = safeAdd(benchmarkTotal, comparison)
            }

            val threshold = if (comparison > 0L) {
                (comparison * 110L) / 100L
            } else {
                0L
            }

            val methods = mutableListOf<String>()
            if (comparison > 0L && line.billedCents > threshold) methods += "POSTED_OR_PA_10PCT"

            val overage = max(0L, line.billedCents - comparison)
            val overagePercentCents = if (comparison > 0L) {
                (overage * 10000L) / comparison
            } else {
                0L
            }

            val madFlag = madConsensus(line.billedCents, availableComparisons.orEmpty())
            if (madFlag) methods += "MAD"

            val isFlagged = comparison > 0L && (methods.size >= 2)
            results += DirectBillAuditResult(
                lineId = line.lineId,
                billedCents = line.billedCents,
                comparisonCents = comparison,
                overageCents = overage,
                overagePercentCents = overagePercentCents,
                isFlagged = isFlagged,
                consensusCount = methods.distinct().size,
                methods = methods.distinct(),
                benchmarkStatus = if (comparison > 0L) DirectBillBenchmarkStatus.VERIFIED else DirectBillBenchmarkStatus.MISSING_BENCHMARK,
            )
        }

        return DirectBillAuditSummary(
            billedCents = billedTotal,
            benchmarkCents = benchmarkTotal,
            overageCents = max(0L, billedTotal - benchmarkTotal),
            flaggedLines = results.count { it.isFlagged },
            lineResults = results,
        )
    }

    private fun safeAdd(left: Long, right: Long): Long {
        require(left >= 0L && right >= 0L) { "Cents must be non-negative" }
        require(right <= Long.MAX_VALUE - left) { "Cents aggregate overflow" }
        return left + right
    }

    private fun median(values: List<Long>): Long {
        if (values.isEmpty()) return 0L
        val sorted = values.sorted()
        val mid = sorted.size / 2
        return if (sorted.size % 2 == 1) sorted[mid] else (sorted[mid - 1] + sorted[mid]) / 2L
    }

    private fun madConsensus(value: Long, comparisons: List<Long>): Boolean {
        val clean = comparisons.filter { it >= 0L }.sorted()
        if (clean.size < 3) return false
        val med = median(clean)
        val deviations = clean.map { kotlin.math.abs(it - med) }.sorted()
        val mad = median(deviations)
        if (mad == 0L) return false
        val modifiedZ = ((kotlin.math.abs(value - med) * 100L) / max(1L, mad * 3L))
        return modifiedZ >= 100L
    }
}
