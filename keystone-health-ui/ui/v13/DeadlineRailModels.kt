package com.keystone.health.ui.v13

// Deadline rail helpers. Uses canonical types from KeystoneV13Models.kt.

import java.time.LocalDate
import java.time.temporal.ChronoUnit

const val ACT85_EFFECTIVE_ISO: String = "2026-12-21"
const val RAIL_WINDOW_DAYS: Long = 90

/** Act 85 of 2026 (HB 2464) takes effect on 2026-12-21, inclusive. */
fun act85Status(todayIso: String): StatuteEffectiveStatus =
    if (todayIso >= ACT85_EFFECTIVE_ISO) StatuteEffectiveStatus.EFFECTIVE else StatuteEffectiveStatus.PENDING

/** Whole days from today to the due date; negative when overdue. */
fun daysUntil(dueIso: String, todayIso: String): Long {
    require(validIsoDate(dueIso)) { "dueIso must be yyyy-MM-dd" }
    require(validIsoDate(todayIso)) { "todayIso must be yyyy-MM-dd" }
    return ChronoUnit.DAYS.between(LocalDate.parse(todayIso), LocalDate.parse(dueIso))
}

/**
 * Share of the [RAIL_WINDOW_DAYS] window still remaining, clamped to 0..1.
 */
fun railRemainingFraction(
    dueIso: String,
    todayIso: String,
    windowDays: Long = RAIL_WINDOW_DAYS
): Float {
    require(windowDays > 0) { "windowDays must be positive" }
    val remaining = daysUntil(dueIso, todayIso)
    if (remaining <= 0) return 0f
    return (remaining.toDouble() / windowDays.toDouble()).toFloat().coerceIn(0f, 1f)
}
