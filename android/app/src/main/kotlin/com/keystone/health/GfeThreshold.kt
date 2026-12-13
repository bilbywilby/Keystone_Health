package com.keystone.health

import java.math.BigDecimal
import java.math.RoundingMode

/** Outcome of comparing a final bill against a Good Faith Estimate. */
enum class GfeStatus {
    PPDR_ELIGIBLE_OVER_400,
    VARIANCE_UNDER_400_THRESHOLD,
    AT_OR_BELOW_GFE,
}

data class GfeVerdict(
    val gfeTotal: BigDecimal,
    val billedTotal: BigDecimal,
    val variance: BigDecimal,
    val status: GfeStatus,
)

/**
 * $400 Patient-Provider Dispute Resolution threshold (45 CFR 149.620).
 *
 * Exact BigDecimal arithmetic only; amounts are quantized to cents with
 * [RoundingMode.HALF_UP]. No Android dependency, so it runs on the host JVM.
 */
object GfeThreshold {

    val PPDR_THRESHOLD: BigDecimal = BigDecimal("400.00")
    private val CENT: BigDecimal = BigDecimal("0.01")
    private val ZERO: BigDecimal = BigDecimal.ZERO

    fun evaluate(gfeTotal: BigDecimal, billedTotal: BigDecimal): GfeVerdict {
        require(gfeTotal.signum() >= 0) { "gfeTotal must be non-negative" }
        require(billedTotal.signum() >= 0) { "billedTotal must be non-negative" }

        val gfe = gfeTotal.setScale(2, RoundingMode.HALF_UP)
        val billed = billedTotal.setScale(2, RoundingMode.HALF_UP)
        val variance = billed.subtract(gfe).setScale(2, RoundingMode.HALF_UP)

        val status = when {
            variance >= PPDR_THRESHOLD -> GfeStatus.PPDR_ELIGIBLE_OVER_400
            variance > ZERO -> GfeStatus.VARIANCE_UNDER_400_THRESHOLD
            else -> GfeStatus.AT_OR_BELOW_GFE
        }
        return GfeVerdict(gfe, billed, variance, status)
    }

    /** Deterministic, human-readable derivation of a verdict. */
    fun reasoning(verdict: GfeVerdict): String {
        return "variance = billed - estimate = " +
            "${verdict.billedTotal.toPlainString()} - ${verdict.gfeTotal.toPlainString()} = " +
            "${verdict.variance.toPlainString()}\n" +
            "threshold = ${PPDR_THRESHOLD.toPlainString()}\n" +
            "status = ${verdict.status.name}"
    }

    /** Convenience overload: evaluates then explains. */
    fun reasoning(billed: BigDecimal, estimate: BigDecimal): String =
        reasoning(evaluate(estimate, billed))
}
