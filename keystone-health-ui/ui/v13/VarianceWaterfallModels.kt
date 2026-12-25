package com.keystone.health.ui.v13

// Variance waterfall models for PA claims: billed vs allowed vs patient share,
// with a modeled deductible-credit range and the SB 88 (Act 52 of 2025)
// diagnostic breast imaging $0 cost-sharing check.
//
// Pure Kotlin/JDK only: no Compose, Android or SQLite handles. Money is exact
// integer cents.

enum class PaClaimCategory { BREAST_DIAGNOSTIC, OTHER }

enum class PaPlanType { COMMERCIAL, PENNIE, ERISA, MEDICARE, MEDICAID, UNKNOWN }

enum class FlagSeverity { INFO, WARN, ERROR }

data class VarianceFlag(
    val ruleId: String,
    val severity: FlagSeverity,
    val message: String
)

data class PaClaimLine(
    val claimId: String,
    val serviceDateIso: String,
    val category: PaClaimCategory,
    val planType: PaPlanType,
    val billedCents: Long,
    val allowedCents: Long,
    val insurerPaidCents: Long,
    val patientShareCents: Long
) {
    init {
        require(claimId.isNotBlank()) { "claimId must not be blank" }
        require(validIsoDate(serviceDateIso)) { "serviceDateIso must be yyyy-MM-dd" }
        require(billedCents >= 0 && allowedCents >= 0 && insurerPaidCents >= 0 && patientShareCents >= 0) {
            "amounts must be non-negative cents"
        }
    }
}

data class WaterfallRow(
    val line: PaClaimLine,
    val creditCents: Long,
    val adjustedPatientShareCents: Long,
    val expectedPatientShareCents: Long,
    val shareVarianceCents: Long,
    val sb88Applies: Boolean,
    val flags: List<VarianceFlag>
) {
    val hasBlockingFlag: Boolean
        get() = flags.any { it.severity == FlagSeverity.ERROR || it.severity == FlagSeverity.WARN }
}

data class WaterfallSummary(
    val rows: List<WaterfallRow>,
    val billedCents: Long,
    val allowedCents: Long,
    val paidCents: Long,
    val rawPatientShareCents: Long,
    val creditCents: Long,
    val adjustedPatientShareCents: Long,
    val flaggedCount: Int,
    val invariantFlagCount: Int,
    val shareSumMismatchCount: Int,
    val sb88Lines: Int,
    val sb88Violations: Int
)

/**
 * SB 88 / Act 52 of 2025: diagnostic breast imaging has no patient cost
 * sharing for state-regulated plans (commercial and Pennie) on services on or
 * after 2025-06-13. ERISA self-funded, Medicare and Medicaid plans are outside
 * the state mandate.
 *
 * The date check is inclusive (`>=`). PaClaimLine validates the date as strict
 * yyyy-MM-dd at construction, so comparing the fixed-width strings is exactly
 * chronological - no locale, timezone or timestamp parsing is involved.
 */
const val SB88_EFFECTIVE_ISO: String = "2025-06-13"

fun sb88Applies(line: PaClaimLine): Boolean =
    line.category == PaClaimCategory.BREAST_DIAGNOSTIC &&
        (line.planType == PaPlanType.COMMERCIAL || line.planType == PaPlanType.PENNIE) &&
        line.serviceDateIso >= SB88_EFFECTIVE_ISO

/** $0 for SB 88 breast imaging, otherwise the allowed amount minus what the plan paid. */
fun expectedPatientShareCents(line: PaClaimLine): Long =
    if (sb88Applies(line)) 0L else (line.allowedCents - line.insurerPaidCents).coerceAtLeast(0L)

/**
 * Builds the waterfall for one deductible-credit range.
 *
 * [creditRange] uses both slider handles: a line receives credit only when its
 * patient share is at least the lower bound, and each line is credited at most
 * the upper bound. The credit can never exceed the line's own share.
 *
 * Lines with an SB 88 violation (non-zero share on in-scope breast imaging)
 * receive no modeled credit, so a statutory non-zero share is never displayed
 * as zero.
 */
fun buildWaterfall(
    lines: List<PaClaimLine>,
    creditRange: LongRange
): WaterfallSummary {
    val lower = creditRange.first.coerceAtLeast(0L)
    val upper = creditRange.last.coerceAtLeast(lower)

    val rows = lines.map { line ->
        val sb88 = sb88Applies(line)
        val expected = expectedPatientShareCents(line)
        val sb88Violation = sb88 && line.patientShareCents > 0
        val eligible = line.patientShareCents >= lower && lower <= upper
        val credit = if (eligible && !sb88Violation) minOf(line.patientShareCents, upper) else 0L
        val adjusted = line.patientShareCents - credit
        val variance = adjusted - expected

        val flags = buildList {
            // Independent checks: no when/else-if chain, so a share or SB 88
            // finding can never suppress a financial invariant finding.
            if (line.allowedCents > line.billedCents) {
                add(VarianceFlag("FIN-INVARIANT", FlagSeverity.ERROR, "Allowed ${formatUsdCents(line.allowedCents)} exceeds billed ${formatUsdCents(line.billedCents)}."))
            }
            if (line.insurerPaidCents > line.allowedCents) {
                add(VarianceFlag("FIN-INVARIANT", FlagSeverity.ERROR, "Plan paid ${formatUsdCents(line.insurerPaidCents)} exceeds allowed ${formatUsdCents(line.allowedCents)}."))
            }
            if (line.patientShareCents + line.insurerPaidCents > line.allowedCents) {
                add(VarianceFlag("FIN-SHARE-SUM", FlagSeverity.ERROR, "Patient share plus plan paid (${formatUsdCents(line.patientShareCents + line.insurerPaidCents)}) exceeds allowed ${formatUsdCents(line.allowedCents)}."))
            }
            if (variance > 0) {
                add(VarianceFlag("SHARE-OVER", FlagSeverity.WARN, "Patient share is ${formatUsdCents(variance)} above the expected ${formatUsdCents(expected)}."))
            } else if (variance < 0) {
                add(VarianceFlag("SHARE-UNDER", FlagSeverity.INFO, "Patient share is ${formatUsdCents(-variance)} below the expected ${formatUsdCents(expected)}."))
            }
            if (sb88 && line.patientShareCents > 0) {
                add(VarianceFlag("SB88-BREAST-SHARE", FlagSeverity.ERROR, "Diagnostic breast imaging should have $0 patient share under SB 88 (Act 52 of 2025); found ${formatUsdCents(line.patientShareCents)}."))
            }
        }

        WaterfallRow(
            line = line,
            creditCents = credit,
            adjustedPatientShareCents = adjusted,
            expectedPatientShareCents = expected,
            shareVarianceCents = variance,
            sb88Applies = sb88,
            flags = flags
        )
    }

    return WaterfallSummary(
        rows = rows,
        billedCents = rows.sumOf { it.line.billedCents },
        allowedCents = rows.sumOf { it.line.allowedCents },
        paidCents = rows.sumOf { it.line.insurerPaidCents },
        rawPatientShareCents = rows.sumOf { it.line.patientShareCents },
        creditCents = rows.sumOf { it.creditCents },
        adjustedPatientShareCents = rows.sumOf { it.adjustedPatientShareCents },
        flaggedCount = rows.count { it.hasBlockingFlag },
        invariantFlagCount = rows.count { r -> r.flags.any { it.ruleId == "FIN-INVARIANT" } },
        shareSumMismatchCount = rows.count { r -> r.flags.any { it.ruleId == "FIN-SHARE-SUM" } },
        sb88Lines = rows.count { it.sb88Applies },
        sb88Violations = rows.count { r -> r.flags.any { it.ruleId == "SB88-BREAST-SHARE" } }
    )
}
