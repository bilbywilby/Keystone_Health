package com.antigem.auditcore

import java.security.MessageDigest
import java.time.LocalDate

// ---------------------------------------------------------------------------
// Money: exact integer cents, never floating point for ledgers.
// ---------------------------------------------------------------------------

@JvmInline
value class Cents(val value: Long) {
    fun usd(): String {
        val sign = if (value < 0) "-" else ""
        val abs = kotlin.math.abs(value)
        return "$sign$${abs / 100}.${(abs % 100).toString().padStart(2, '0')}"
    }

    companion object {
        private val USD = Regex("""^-?\d+(\.\d{1,2})?$""")

        /** Parses "1,200.00" / "$1,200.00" into cents; null when not a valid dollar amount. */
        fun parse(text: String): Cents? {
            val cleaned = text.trim().replace("$", "").replace(",", "")
            if (!USD.matches(cleaned)) return null
            val negative = cleaned.startsWith("-")
            val body = cleaned.removePrefix("-")
            val (dollars, frac) = body.split(".").let { it[0] to it.getOrElse(1) { "" } }
            val cents = dollars.toLong() * 100 + (frac + "00").take(2).toLong()
            return Cents(if (negative) -cents else cents)
        }
    }
}

// ---------------------------------------------------------------------
// 1. Rating-area / carrier rate delta (basis points, exact rounding).
// ---------------------------------------------------------------------

/**
 * Percent change from requested to approved, in basis points, rounded half
 * away from zero. 10000 bps = 100%. Returns 0 when the requested rate is 0
 * only if approved is also 0; otherwise throws (a 0 baseline cannot have a
 * meaningful percentage).
 */
fun rateDeltaBasisPoints(requested: Long, approved: Long): Long {
    require(requested > 0) { "requested rate must be positive to compute a percentage delta" }
    val num = (approved - requested) * 10_000L
    val den = requested
    return if (num >= 0) (num + den / 2) / den else -((-num + den / 2) / den)
}

// ---------------------------------------------------------------------
// 2. Deductible / OOP max / coinsurance projection.
// ---------------------------------------------------------------------

data class CostShareProjection(
    val patientShare: Cents,
    val appliedToDeductible: Cents,
    val coinsurance: Cents,
    val cappedAtOopMax: Boolean,
)

/**
 * Projects the patient share for one allowed amount: deductible first, then
 * coinsurance on the remainder, capped by the remaining out-of-pocket max.
 */
fun projectCostShare(
    allowed: Cents,
    remainingDeductible: Cents,
    coinsuranceBasisPoints: Long,
    oopMax: Cents,
    alreadyPaidOop: Cents,
): CostShareProjection {
    require(allowed.value >= 0) { "allowed amount must be non-negative" }
    require(remainingDeductible.value >= 0) { "remaining deductible must be non-negative" }
    require(coinsuranceBasisPoints in 0..10_000) { "coinsurance must be 0..10000 basis points" }
    val remainingOop = Cents((oopMax.value - alreadyPaidOop.value).coerceAtLeast(0))

    val toDeductible = minOf(remainingDeductible.value, allowed.value)
    val afterDeductible = allowed.value - toDeductible
    val coins = (afterDeductible * coinsuranceBasisPoints + 5_000) / 10_000
    val raw = toDeductible + coins
    val capped = raw > remainingOop.value
    val share = if (capped) remainingOop.value else raw
    return CostShareProjection(
        patientShare = Cents(share),
        appliedToDeductible = Cents(toDeductible),
        coinsurance = Cents(coins),
        cappedAtOopMax = capped,
    )
}

// ---------------------------------------------------------------------
// 3. Batch outlier detection with >=2-of-3 consensus (anti-poisoning).
// ---------------------------------------------------------------------

enum class OutlierMethod { Z_SCORE, MAD, IQR }

data class OutlierFlag(
    val index: Int,
    val value: Long,
    val methods: Set<OutlierMethod>,
) {
    val confirmed: Boolean get() = methods.size >= 2
}

data class OutlierReport(
    val count: Int,
    val median: Double,
    val mad: Double,
    val q1: Double,
    val q3: Double,
    val flags: List<OutlierFlag>,
    val madAvailable: Boolean,
)

private fun median(sorted: List<Long>): Double {
    require(sorted.isNotEmpty()) { "median needs at least one value" }
    val n = sorted.size
    return if (n % 2 == 1) sorted[n / 2].toDouble() else (sorted[n / 2 - 1] + sorted[n / 2]) / 2.0
}

private fun quantile(sorted: List<Long>, p: Double): Double {
    if (sorted.isEmpty()) return 0.0
    val pos = (sorted.size - 1) * p
    val lo = kotlin.math.floor(pos).toInt()
    val hi = kotlin.math.ceil(pos).toInt()
    return if (lo == hi) sorted[lo].toDouble() else sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo)
}

/**
 * Flags outliers by Z-score, MAD and IQR; only a value flagged by at least two
 * methods is [OutlierFlag.confirmed]. A single stretched mean or a zero MAD
 * never confirms an anomaly on its own.
 */
fun evaluateOutliers(values: List<Long>): OutlierReport {
    require(values.size >= 8) { "outlier detection needs at least 8 values" }
    val sorted = values.sorted()
    val n = values.size.toDouble()
    val mean = values.sum().toDouble() / n
    val stddev = kotlin.math.sqrt(values.sumOf { (it - mean) * (it - mean) } / n)
    val med = median(sorted)
    val mad = median(sorted.map { kotlin.math.abs(it - med).toLong() }.sorted())
    val q1 = quantile(sorted, 0.25)
    val q3 = quantile(sorted, 0.75)
    val iqr = q3 - q1

    val flags = values.mapIndexedNotNull { index, value ->
        val methods = mutableSetOf<OutlierMethod>()
        if (stddev > 0.0 && kotlin.math.abs(value - mean) / stddev > 3.5) methods.add(OutlierMethod.Z_SCORE)
        if (mad > 0.0 && 0.6745 * kotlin.math.abs(value - med) / mad > 3.5) methods.add(OutlierMethod.MAD)
        if (iqr > 0.0 && (value < q1 - 1.5 * iqr || value > q3 + 1.5 * iqr)) methods.add(OutlierMethod.IQR)
        if (methods.isEmpty()) null else OutlierFlag(index, value, methods)
    }
    return OutlierReport(
        count = values.size,
        median = med,
        mad = mad,
        q1 = q1,
        q3 = q3,
        flags = flags,
        madAvailable = mad > 0.0,
    )
}

// ---------------------------------------------------------------------
// 4. Replay protection: composite SHA-256 fingerprints.
// ---------------------------------------------------------------------

data class IngestRecord(
    val policyToken: String,
    val serviceDate: String,
    val provider: String,
    val billed: Cents,
)

data class DuplicateGroup(
    val hash: String,
    val indices: List<Int>,
)

private fun sha256Hex(text: String): String =
    MessageDigest.getInstance("SHA-256")
        .digest(text.toByteArray(Charsets.UTF_8))
        .joinToString("") { "%02x".format(it) }

/** Canonicalizes whitespace/case so variant replays hash identically. */
fun recordFingerprint(record: IngestRecord): String {
    require(record.policyToken.isNotBlank()) { "policy token must not be blank" }
    val canonical = listOf(
        record.policyToken.trim(),
        record.serviceDate.trim(),
        record.provider.trim().lowercase().replace(Regex("\\s+"), " "),
        record.billed.value.toString(),
    ).joinToString("|")
    return sha256Hex(canonical)
}

/** Groups records by fingerprint; only groups with more than one record are returned. */
fun duplicateGroups(records: List<IngestRecord>): List<DuplicateGroup> =
    records.mapIndexed { index, record -> index to recordFingerprint(record) }
        .groupBy({ it.second }, { it.first })
        .filterValues { it.size > 1 }
        .map { (hash, indices) -> DuplicateGroup(hash, indices) }
        .sortedBy { it.indices.first() }

// ---------------------------------------------------------------------
// 5. GFE good-faith-estimate variance ($400 PPDR threshold).
// ---------------------------------------------------------------------

enum class GfeStatus { AT_OR_BELOW_GFE, VARIANCE_UNDER_400, PPDR_ELIGIBLE_OVER_400 }

const val GFE_THRESHOLD_CENTS: Long = 40_000 // $400.00

fun gfeVarianceStatus(gfeEstimate: Cents, finalBilled: Cents): GfeStatus {
    require(gfeEstimate.value >= 0) { "GFE estimate must be non-negative" }
    require(finalBilled.value >= 0) { "final billed amount must be non-negative" }
    val variance = finalBilled.value - gfeEstimate.value
    return when {
        variance <= 0 -> GfeStatus.AT_OR_BELOW_GFE
        variance >= GFE_THRESHOLD_CENTS -> GfeStatus.PPDR_ELIGIBLE_OVER_400
        else -> GfeStatus.VARIANCE_UNDER_400
    }
}

// ---------------------------------------------------------------------
// 6. Conditional statute applicability (never an overconfident boolean).
// ---------------------------------------------------------------------

enum class PlanRegulatoryType { COMMERCIAL_FULLY_INSURED, PENNIE, ERISA_SELF_FUNDED, MEDICARE, MEDICAID, UNKNOWN }

data class StatuteWindow(
    val id: String,
    val start: LocalDate,
    val end: LocalDate,
    val applicable: Set<PlanRegulatoryType>,
    val excluded: Set<PlanRegulatoryType> = emptySet(),
)

sealed class Applicability {
    data object Applicable : Applicability()
    data class Inapplicable(val reason: String) : Applicability()
    data class Inconclusive(val reason: String) : Applicability()
}

fun evaluateStatute(
    statute: StatuteWindow,
    planType: PlanRegulatoryType,
    serviceDate: LocalDate?,
): Applicability {
    if (serviceDate == null) return Applicability.Inconclusive("service date missing")
    if (serviceDate.isBefore(statute.start) || serviceDate.isAfter(statute.end)) {
        return Applicability.Inapplicable("outside effective window ${statute.start}..${statute.end}")
    }
    if (planType in statute.excluded) {
        return Applicability.Inapplicable("plan type $planType is excluded")
    }
    if (planType == PlanRegulatoryType.UNKNOWN || planType !in statute.applicable) {
        return Applicability.Inconclusive("verify plan regulatory type for ${statute.id}")
    }
    return Applicability.Applicable
}
