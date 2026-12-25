package com.keystone.health.feature.appeals

import com.keystone.health.core.data.model.AppealRecord
import java.time.LocalDate
import java.time.temporal.ChronoUnit

enum class AppealDeadlineUrgency {
    OVERDUE,
    DUE_SOON,
    ON_TRACK,
}

data class AppealDeadlineStatus(
    val noticeDate: LocalDate,
    val dueDate: LocalDate,
    val daysRemaining: Long,
    val urgency: AppealDeadlineUrgency,
) {
    val isOverdue: Boolean
        get() = urgency == AppealDeadlineUrgency.OVERDUE
}

/**
 * Filing-window status. [filingWindowDays] comes from versioned PA rules and
 * is required; there is no statutory default here.
 */
fun appealDeadlineStatus(
    noticeDate: LocalDate,
    currentDate: LocalDate,
    filingWindowDays: Long,
    dueSoonThresholdDays: Long = 14L,
): AppealDeadlineStatus {
    require(filingWindowDays > 0L) { "filingWindowDays must be positive" }
    require(dueSoonThresholdDays >= 0L) { "dueSoonThresholdDays must be >= 0" }
    val threshold = dueSoonThresholdDays.coerceAtMost(filingWindowDays)
    val dueDate = noticeDate.plusDays(filingWindowDays)
    val daysRemaining = ChronoUnit.DAYS.between(currentDate, dueDate)
    val urgency = when {
        daysRemaining < 0L -> AppealDeadlineUrgency.OVERDUE
        daysRemaining <= threshold -> AppealDeadlineUrgency.DUE_SOON
        else -> AppealDeadlineUrgency.ON_TRACK
    }
    return AppealDeadlineStatus(
        noticeDate = noticeDate,
        dueDate = dueDate,
        daysRemaining = daysRemaining,
        urgency = urgency,
    )
}

fun appealDeadlineStatus(
    appeal: AppealRecord,
    currentDate: LocalDate,
    filingWindowDays: Long,
    dueSoonThresholdDays: Long = 14L,
): AppealDeadlineStatus = appealDeadlineStatus(
    noticeDate = appeal.noticeDate,
    currentDate = currentDate,
    filingWindowDays = filingWindowDays,
    dueSoonThresholdDays = dueSoonThresholdDays,
)

data class PrioritizedAppeal(
    val appeal: AppealRecord,
    val deadlineStatus: AppealDeadlineStatus,
    val stepCounts: AppealStepCounts,
    val varianceCents: Long,
)

/**
 * Counts describe the whole queue: completed appeals are counted separately
 * and excluded from urgency buckets and variance totals.
 */
data class AppealQueueSummary(
    val totalAppealCount: Int,
    val activeAppealCount: Int,
    val completedAppealCount: Int,
    val overdueCount: Int,
    val dueSoonCount: Int,
    val onTrackCount: Int,
    val overdueVarianceCents: Long,
    val dueSoonVarianceCents: Long,
    val onTrackVarianceCents: Long,
) {
    val totalVarianceCents: Long
        get() = Math.addExact(
            Math.addExact(overdueVarianceCents, dueSoonVarianceCents),
            onTrackVarianceCents,
        )
}

private fun urgencyRank(urgency: AppealDeadlineUrgency): Int = when (urgency) {
    AppealDeadlineUrgency.OVERDUE -> 0
    AppealDeadlineUrgency.DUE_SOON -> 1
    AppealDeadlineUrgency.ON_TRACK -> 2
}

fun appealQueueSummary(
    appeals: List<AppealRecord>,
    currentDate: LocalDate,
    filingWindowDays: Long,
    varianceByClaimId: Map<String, Long> = emptyMap(),
    dueSoonThresholdDays: Long = 14L,
): AppealQueueSummary {
    var active = 0
    var completed = 0
    var overdue = 0
    var dueSoon = 0
    var onTrack = 0
    var overdueVariance = 0L
    var dueSoonVariance = 0L
    var onTrackVariance = 0L

    for (appeal in appeals) {
        val counts = appealStepCounts(appeal.steps)
        if (counts.isAllCompleted) {
            completed++
            continue
        }
        active++
        val deadline = appealDeadlineStatus(
            appeal = appeal,
            currentDate = currentDate,
            filingWindowDays = filingWindowDays,
            dueSoonThresholdDays = dueSoonThresholdDays,
        )
        val variance = (varianceByClaimId[appeal.claimId] ?: 0L).coerceAtLeast(0L)
        when (deadline.urgency) {
            AppealDeadlineUrgency.OVERDUE -> {
                overdue++
                overdueVariance = Math.addExact(overdueVariance, variance)
            }
            AppealDeadlineUrgency.DUE_SOON -> {
                dueSoon++
                dueSoonVariance = Math.addExact(dueSoonVariance, variance)
            }
            AppealDeadlineUrgency.ON_TRACK -> {
                onTrack++
                onTrackVariance = Math.addExact(onTrackVariance, variance)
            }
        }
    }

    return AppealQueueSummary(
        totalAppealCount = appeals.size,
        activeAppealCount = active,
        completedAppealCount = completed,
        overdueCount = overdue,
        dueSoonCount = dueSoon,
        onTrackCount = onTrack,
        overdueVarianceCents = overdueVariance,
        dueSoonVarianceCents = dueSoonVariance,
        onTrackVarianceCents = onTrackVariance,
    )
}

/**
 * Deterministic queue order: open appeals before completed ones, then
 * OVERDUE → DUE_SOON → ON_TRACK, then descending variance, fewer days
 * remaining, and finally appeal ID.
 */
fun prioritizeAppeals(
    appeals: List<AppealRecord>,
    currentDate: LocalDate,
    filingWindowDays: Long,
    varianceByClaimId: Map<String, Long> = emptyMap(),
    includeCompleted: Boolean = false,
    dueSoonThresholdDays: Long = 14L,
): List<PrioritizedAppeal> = appeals
    .asSequence()
    .map { appeal ->
        PrioritizedAppeal(
            appeal = appeal,
            deadlineStatus = appealDeadlineStatus(
                appeal = appeal,
                currentDate = currentDate,
                filingWindowDays = filingWindowDays,
                dueSoonThresholdDays = dueSoonThresholdDays,
            ),
            stepCounts = appealStepCounts(appeal.steps),
            varianceCents = (varianceByClaimId[appeal.claimId] ?: 0L)
                .coerceAtLeast(0L),
        )
    }
    .filter { includeCompleted || !it.stepCounts.isAllCompleted }
    .sortedWith(
        compareBy<PrioritizedAppeal> { if (it.stepCounts.isAllCompleted) 1 else 0 }
            .thenBy { urgencyRank(it.deadlineStatus.urgency) }
            .thenByDescending { it.varianceCents }
            .thenBy { it.deadlineStatus.daysRemaining }
            .thenBy { it.appeal.id },
    )
    .toList()
