package com.keystone.health.ui.v13

// Cost & Pennie simulator models: out-of-pocket exposure and Advance Premium
// Tax Credit (APTC) reconciliation when income is under-reported.
//
// The FPL guidelines, applicable-percentage sliding scale and repayment caps
// below are ILLUSTRATIVE PLACEHOLDERS for the current plan year, not the
// official HHS/IRS tables. Exact cents and BigDecimal percentages only.

import java.math.BigDecimal
import java.math.RoundingMode

// Illustrative federal poverty guideline: base for one person plus an amount
// for every additional household member.
const val FPL_BASE_CENTS: Long = 1_565_000L
const val FPL_PER_PERSON_CENTS: Long = 550_000L

private val HUNDRED: BigDecimal = BigDecimal(100)

fun fplGuidelineCents(householdSize: Int): Long {
    require(householdSize >= 1) { "householdSize must be at least 1" }
    return FPL_BASE_CENTS + (householdSize - 1) * FPL_PER_PERSON_CENTS
}

/** FPL percentage for display, rounded HALF_UP to two decimals. */
fun fplPercent(incomeCents: Long, householdSize: Int): BigDecimal {
    require(incomeCents >= 0) { "incomeCents must be non-negative" }
    return BigDecimal(incomeCents)
        .multiply(HUNDRED)
        .divide(BigDecimal(fplGuidelineCents(householdSize)), 2, RoundingMode.HALF_UP)
}

/**
 * Applicable percentage of income (the ACA sliding scale), piecewise linear
 * between the documented breakpoints. Clamped to 0..9.5 outside the range.
 */
fun applicablePercentage(fplPct: BigDecimal): BigDecimal {
    val pct = fplPct.coerceIn(BigDecimal.ZERO, BigDecimal(400))
    return when {
        pct < BigDecimal(150) -> lerp("0.0", "2.0", pct, 100)
        pct < BigDecimal(200) -> lerp("2.0", "4.0", pct, 150)
        pct < BigDecimal(250) -> lerp("4.0", "6.3", pct, 200)
        pct < BigDecimal(300) -> lerp("6.3", "8.05", pct, 250)
        else -> lerp("8.05", "9.5", pct, 300)
    }.setScale(4, RoundingMode.HALF_UP)
}

private fun lerp(
    start: String,
    end: String,
    value: BigDecimal,
    lowerBound: Int
): BigDecimal {
    val a = BigDecimal(start)
    val b = BigDecimal(end)
    val span = BigDecimal(if (lowerBound == 300) 100 else 50)
    val fraction = value.subtract(BigDecimal(lowerBound))
        .divide(span, 6, RoundingMode.HALF_UP)
        .coerceIn(BigDecimal.ZERO, BigDecimal.ONE)
    return a.add(b.subtract(a).multiply(fraction))
}

/**
 * Repayment cap for APTC reconciliation; null at or above 400% FPL because
 * 26 U.S.C. 36B(c)(1)(A) requires income *less than* 400% of the poverty line.
 * The cliff is compared on exact income cents, never on the rounded
 * percentage, so a household at 400.004% cannot keep a cap by rounding.
 */
fun repaymentCapCents(incomeCents: Long, householdSize: Int): Long? {
    require(incomeCents >= 0) { "incomeCents must be non-negative" }
    val guideline = fplGuidelineCents(householdSize)
    // 400% of the poverty line is four times the guideline (cents stay exact).
    if (incomeCents >= guideline * 4) return null
    val fplPct = fplPercent(incomeCents, householdSize)
    val single = when {
        fplPct < BigDecimal(200) -> 37_500L
        fplPct < BigDecimal(300) -> 97_500L
        else -> 157_500L
    }
    return if (householdSize > 1) single * 2 else single
}

data class PennieSimulatorInput(
    val householdSize: Int,
    val annualIncomeCents: Long,
    val unreportedIncomeCents: Long = 0L,
    val benchmarkPremiumCents: Long,
    val enrolledPremiumCents: Long,
    val advanceCreditReceivedCents: Long,
    val deductibleRemainingCents: Long = 0L,
    val copayCents: Long = 0L,
    val coinsurancePct: Int = 20,
    val serviceCostCents: Long = 0L,
    val outOfPocketMaxCents: Long = 0L
) {
    init {
        require(householdSize in 1..12) { "householdSize must be 1..12" }
        require(
            annualIncomeCents >= 0 && unreportedIncomeCents >= 0 &&
                benchmarkPremiumCents >= 0 && enrolledPremiumCents >= 0 &&
                advanceCreditReceivedCents >= 0 && deductibleRemainingCents >= 0 &&
                copayCents >= 0 && serviceCostCents >= 0 && outOfPocketMaxCents >= 0
        ) { "amounts must be non-negative cents" }
        require(coinsurancePct in 0..100) { "coinsurancePct must be 0..100" }
    }
}

data class PennieSimulatorResult(
    val householdIncomeCents: Long,
    val fplPct: BigDecimal,
    val applicablePct: BigDecimal,
    val expectedContributionCents: Long,
    val computedAptcCents: Long,
    val advanceCreditCents: Long,
    /** Positive means the household must repay part of the advance credit. */
    val reconciliationCents: Long,
    val repaymentCapCents: Long?,
    val cappedReconciliationCents: Long,
    val deductibleAppliedCents: Long,
    val coinsuranceCents: Long,
    val outOfPocketCents: Long,
    /**
     * Signed cash impact: the capped APTC reconciliation (positive = repay,
     * negative = refund that reduces the outlay) plus this claim's
     * out-of-pocket exposure.
     */
    val netHouseholdImpactCents: Long,
    val flags: List<String>
)

fun simulatePennie(input: PennieSimulatorInput): PennieSimulatorResult {
    val income = input.annualIncomeCents + input.unreportedIncomeCents
    val fplPct = fplPercent(income, input.householdSize)
    val applicable = applicablePercentage(fplPct)

    val contribution = BigDecimal(income)
        .multiply(applicable)
        .divide(HUNDRED, 0, RoundingMode.HALF_UP)
        .longValueExact()
    val computedAptc = (input.benchmarkPremiumCents - contribution)
        .coerceIn(0L, input.enrolledPremiumCents)

    val reconciliation = input.advanceCreditReceivedCents - computedAptc
    val cap = repaymentCapCents(income, input.householdSize)
    val capped = if (reconciliation > 0 && cap != null) {
        minOf(reconciliation, cap)
    } else {
        reconciliation
    }

    val deductibleApplied = minOf(input.deductibleRemainingCents, input.serviceCostCents)
    val postDeductible = input.serviceCostCents - deductibleApplied
    val coinsurance = BigDecimal(postDeductible)
        .multiply(BigDecimal(input.coinsurancePct))
        .divide(HUNDRED, 0, RoundingMode.HALF_UP)
        .longValueExact()
    // The copay is a per-service fee: no service, no copay.
    val copayApplied = if (input.serviceCostCents > 0) input.copayCents else 0L
    val rawOutOfPocket = copayApplied + deductibleApplied + coinsurance
    val outOfPocket = if (input.outOfPocketMaxCents > 0) {
        minOf(rawOutOfPocket, input.outOfPocketMaxCents)
    } else {
        rawOutOfPocket
    }

    val flags = buildList {
        if (income == 0L) add("Income is required to estimate the premium tax credit.")
        if (computedAptc == 0L && input.advanceCreditReceivedCents > 0) {
            add("No final credit: the full advance amount is reconciled.")
        }
        if (cap == null) {
            add("Above 400% FPL: no repayment cap applies.")
        }
        if (reconciliation > 0) {
            add("Income increase repays ${formatUsdCents(capped)} of advance credit.")
        } else if (reconciliation < 0) {
            add("Additional credit of ${formatUsdCents(-reconciliation)} is due.")
        }
        if (input.unreportedIncomeCents > 0) {
            add("Unreported income of ${formatUsdCents(input.unreportedIncomeCents)} is included.")
        }
    }

    return PennieSimulatorResult(
        householdIncomeCents = income,
        fplPct = fplPct,
        applicablePct = applicable,
        expectedContributionCents = contribution,
        computedAptcCents = computedAptc,
        advanceCreditCents = input.advanceCreditReceivedCents,
        reconciliationCents = reconciliation,
        repaymentCapCents = cap,
        cappedReconciliationCents = capped,
        deductibleAppliedCents = deductibleApplied,
        coinsuranceCents = coinsurance,
        outOfPocketCents = outOfPocket,
        netHouseholdImpactCents = capped + outOfPocket,
        flags = flags
    )
}
