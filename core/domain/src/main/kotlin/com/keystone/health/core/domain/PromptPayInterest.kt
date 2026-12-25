package com.keystone.health.core.domain

import java.math.BigDecimal
import java.math.RoundingMode
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/**
 * Prompt-pay interest, as reported for Act 146: 10% annual interest on an
 * unpaid clean-claim balance, at least $2.00 payable.
 *
 * Derivation (see docs/RESEARCH.md, "Derivations"):
 *
 *     interest(dollars) = P * 0.10 * d / 365
 *     interest(cents)   = P(cents) * d / 3650        [365 * 10]
 *
 * rounded HALF_UP to whole cents. The statute text controls; this is
 * arithmetic support for review, not a legal determination.
 */
data class PromptPayInterest(
    val principalCents: Long,
    val daysOverdue: Long,
    val minimumPayableCents: Long = 200L,
) {
    init {
        require(principalCents >= 0L) { "principalCents must not be negative" }
        require(daysOverdue >= 0L) { "daysOverdue must not be negative" }
        require(minimumPayableCents >= 0L) { "minimumPayableCents must not be negative" }
    }

    /** Exact interest in whole cents, HALF_UP. BigDecimal avoids Long overflow. */
    val exactInterestCents: BigDecimal
        get() = BigDecimal.valueOf(principalCents)
            .multiply(BigDecimal.valueOf(daysOverdue))
            .divide(BigDecimal.valueOf(3650L), 0, RoundingMode.HALF_UP)

    /** Interest actually owed: zero while the computed amount is below the floor. */
    val payableCents: Long
        get() = if (exactInterestCents >= BigDecimal.valueOf(minimumPayableCents)) {
            exactInterestCents.toLong()
        } else {
            0L
        }

    companion object {
        /** Days from the payment deadline to the payment date (0 if on time). */
        fun daysOverdue(deadline: LocalDate, paidOn: LocalDate): Long =
            if (paidOn.isAfter(deadline)) ChronoUnit.DAYS.between(deadline, paidOn) else 0L
    }
}
