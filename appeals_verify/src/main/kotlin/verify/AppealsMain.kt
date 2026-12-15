package verify

import com.keystone.health.core.data.model.AppealRecord
import com.keystone.health.core.data.model.AppealStep
import com.keystone.health.core.data.model.AppealStepState
import com.keystone.health.feature.appeals.AppealDeadlineUrgency
import com.keystone.health.feature.appeals.AppealStepCounts
import com.keystone.health.feature.appeals.advanceAppealStep
import com.keystone.health.feature.appeals.appealCompletionRatio
import com.keystone.health.feature.appeals.appealDeadlineStatus
import com.keystone.health.feature.appeals.appealQueueSummary
import com.keystone.health.feature.appeals.appealStepCounts
import com.keystone.health.feature.appeals.appealStepProgressLabel
import com.keystone.health.feature.appeals.appealStepStatusLabel
import com.keystone.health.feature.appeals.completeAppealStep
import com.keystone.health.feature.appeals.prioritizeAppeals
import java.time.LocalDate

private val PENDING = AppealStepState.PENDING
private val ACTIVE = AppealStepState.ACTIVE
private val COMPLETED = AppealStepState.COMPLETED

private val today: LocalDate = LocalDate.of(2026, 12, 14)
private var checks = 0
private val failures = mutableListOf<String>()

private fun check(condition: Boolean, message: String) {
    checks++
    if (!condition) failures += message
}

private fun checkFails(message: String, block: () -> Unit) {
    checks++
    try {
        block()
    } catch (expected: IllegalArgumentException) {
        return
    }
    failures += message
}

private fun step(id: String, state: AppealStepState): AppealStep =
    AppealStep(id = id, title = "Step $id", state = state)

fun main() {
    // Counts
    check(appealStepCounts(emptyList()).totalCount == 0, "empty counts")
    check(!appealStepCounts(emptyList()).isAllCompleted, "empty is not all-completed")
    val partial = listOf(step("s1", COMPLETED), step("s2", ACTIVE), step("s3", PENDING))
    check(appealStepCounts(partial) == AppealStepCounts(3, 1), "partial counts")
    check(
        appealStepCounts(listOf(step("s1", COMPLETED))).isAllCompleted,
        "single completed step is all-completed",
    )
    checkFails("invalid counts rejected") { AppealStepCounts(totalCount = 3, completedCount = 4) }
    checkFails("completedDate requires COMPLETED") {
        AppealStep(id = "x", title = "X", state = PENDING, completedDate = today)
    }

    // Status labels
    check(appealStepStatusLabel(ACTIVE) == "In Progress", "active label")
    check(
        appealStepStatusLabel(partial[1], stepNumber = 2, totalSteps = 3) ==
            "Step 2 of 3 · In Progress",
        "indexed label",
    )
    check(
        appealStepStatusLabel(partial[1], stepNumber = 5, totalSteps = 3) ==
            "Step 5 · In Progress",
        "out-of-range index is not clamped into a lie",
    )

    // Advance from an active middle step
    val advanced = advanceAppealStep(partial, today)
    check(advanced.completedStepId == "s2", "completed active step")
    check(advanced.activatedStepId == "s3", "activated next step")
    check(advanced.steps[1].state == COMPLETED, "completed state")
    check(advanced.steps[1].completedDate == today, "completed date")
    check(advanced.steps[2].state == ACTIVE, "next step active")

    // Multiple active steps are normalized to one
    val multiActive = listOf(step("s1", ACTIVE), step("s2", ACTIVE), step("s3", PENDING))
    val normalized = advanceAppealStep(multiActive, today)
    check(
        normalized.steps.count { it.state == ACTIVE } == 1,
        "single active after normalization",
    )
    check(
        normalized.steps[1].state == ACTIVE,
        "first pending after the completed step is activated",
    )

    // Completed-next-step gap
    val gap = listOf(step("s1", ACTIVE), step("s2", COMPLETED), step("s3", PENDING))
    check(
        advanceAppealStep(gap, today).activatedStepId == "s3",
        "skips an already-completed next step",
    )

    // Last active step
    val last = listOf(step("s1", COMPLETED), step("s2", ACTIVE))
    val lastResult = advanceAppealStep(last, today)
    check(lastResult.completedStepId == "s2", "last step completed")
    check(lastResult.activatedStepId == null, "no step after the last")
    check(lastResult.advanced, "completion counts as advanced")

    // Activation-only transition
    val inactive = listOf(step("s1", PENDING), step("s2", PENDING))
    val activation = advanceAppealStep(inactive, today)
    check(activation.completedStepId == null, "activation-only completes nothing")
    check(activation.activatedStepId == "s1", "first pending activated")
    check(activation.advanced, "activation counts as advanced")

    // Nothing left to advance
    check(
        !advanceAppealStep(listOf(step("s1", COMPLETED)), today).advanced,
        "all-completed returns no advance",
    )
    check(!advanceAppealStep(emptyList(), today).advanced, "empty list returns no advance")

    // Targeted completion
    val base = listOf(step("s1", PENDING), step("s2", PENDING), step("s3", PENDING))
    val targeted = completeAppealStep(base, stepId = "s2", completedDate = today)
    check(targeted.completedStepId == "s2", "targeted step completed")
    check(targeted.steps[1].state == COMPLETED, "targeted state")
    check(targeted.steps[2].state == ACTIVE, "next pending activated")
    check(targeted.steps[0].state == PENDING, "earlier step untouched")
    check(!completeAppealStep(base, "missing", today).advanced, "unknown step is a no-op")
    check(
        !completeAppealStep(targeted.steps, "s2", today).advanced,
        "already-completed step is a no-op",
    )

    // Targeted completion normalizes other active steps
    val demoted = completeAppealStep(
        steps = listOf(step("s1", ACTIVE), step("s2", PENDING), step("s3", ACTIVE)),
        stepId = "s2",
        completedDate = today,
    )
    check(
        demoted.steps.count { it.state == ACTIVE } <= 1,
        "at most one active after targeted completion",
    )

    // Completion ratio
    check(appealCompletionRatio(emptyList()).percentage == 0, "empty ratio")
    check(appealCompletionRatio(partial).percentage == 33, "one third rounds to 33")
    check(
        appealCompletionRatio(
            listOf(step("a", COMPLETED), step("b", COMPLETED), step("c", PENDING)),
        ).percentage == 67,
        "two thirds rounds to 67",
    )
    check(appealCompletionRatio(listOf(step("a", COMPLETED))).ratio == 1f, "full ratio")

    // Progress labels
    check(
        appealStepProgressLabel(appealStepCounts(emptyList())) == "No steps configured",
        "empty label",
    )
    check(
        appealStepProgressLabel(appealStepCounts(partial)) ==
            "Completed 1 of 3 (2 remaining)",
        "partial label",
    )
    check(
        appealStepProgressLabel(appealStepCounts(listOf(step("a", COMPLETED)))) ==
            "All 1 step completed",
        "singular label",
    )

    // Deadline boundaries
    val window = 180L
    check(
        appealDeadlineStatus(today.minusDays(window), today, window).urgency ==
            AppealDeadlineUrgency.DUE_SOON,
        "due today is due soon",
    )
    check(
        appealDeadlineStatus(today.plusDays(14).minusDays(window), today, window).urgency ==
            AppealDeadlineUrgency.DUE_SOON,
        "14 days is due soon",
    )
    check(
        appealDeadlineStatus(today.plusDays(15).minusDays(window), today, window).urgency ==
            AppealDeadlineUrgency.ON_TRACK,
        "15 days is on track",
    )
    check(
        appealDeadlineStatus(today.minusDays(window + 1), today, window).urgency ==
            AppealDeadlineUrgency.OVERDUE,
        "past due is overdue",
    )
    checkFails("non-positive filing window rejected") {
        appealDeadlineStatus(today, today, 0L)
    }

    // Queue summary and prioritization
    fun queueAppeal(id: String, daysRemaining: Long, completed: Boolean): AppealRecord =
        AppealRecord(
            id = id,
            claimId = "CLM-$id",
            denialCode = "CO-50",
            noticeDate = today.plusDays(daysRemaining).minusDays(window),
            steps = listOf(step("s1", if (completed) COMPLETED else ACTIVE)),
        )

    val queue = listOf(
        queueAppeal("A", 5L, false),
        queueAppeal("B", 30L, false),
        queueAppeal("C", -2L, false),
        queueAppeal("D", 1L, true),
    )
    val variances = mapOf(
        "CLM-A" to 1_000L,
        "CLM-B" to 2_000L,
        "CLM-C" to 500L,
        "CLM-D" to 9_999L,
    )
    val summary = appealQueueSummary(queue, today, window, variances)
    check(summary.totalAppealCount == 4, "queue total")
    check(summary.activeAppealCount == 3, "queue active")
    check(summary.completedAppealCount == 1, "queue completed")
    check(
        summary.overdueCount == 1 &&
            summary.dueSoonCount == 1 &&
            summary.onTrackCount == 1,
        "queue urgency counts",
    )
    check(summary.overdueVarianceCents == 500L, "overdue variance bucket")
    check(summary.dueSoonVarianceCents == 1_000L, "due-soon variance bucket")
    check(summary.onTrackVarianceCents == 2_000L, "on-track variance bucket")
    check(summary.totalVarianceCents == 3_500L, "completed variance excluded")

    check(
        prioritizeAppeals(queue, today, window, variances).map { it.appeal.id } ==
            listOf("C", "A", "B"),
        "open order is overdue, due soon, on track",
    )
    check(
        prioritizeAppeals(
            queue,
            today,
            window,
            variances,
            includeCompleted = true,
        ).map { it.appeal.id } == listOf("C", "A", "B", "D"),
        "completed appeals sort last",
    )

    if (failures.isNotEmpty()) {
        failures.forEach { println("FAIL: $it") }
        kotlin.system.exitProcess(1)
    }
    println("OK: $checks appeals checks passed")
}
