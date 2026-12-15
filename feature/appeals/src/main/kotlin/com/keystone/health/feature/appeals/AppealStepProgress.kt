package com.keystone.health.feature.appeals

import com.keystone.health.core.data.model.AppealStep
import com.keystone.health.core.data.model.AppealStepState
import java.time.LocalDate
import kotlin.math.roundToInt

data class AppealStepCounts(
    val totalCount: Int,
    val completedCount: Int,
) {
    init {
        require(totalCount >= 0) { "totalCount must be >= 0" }
        require(completedCount in 0..totalCount) {
            "completedCount must be in 0..totalCount"
        }
    }

    val remainingCount: Int
        get() = totalCount - completedCount

    val isAllCompleted: Boolean
        get() = totalCount > 0 && remainingCount == 0
}

data class AppealStepAdvanceResult(
    val steps: List<AppealStep>,
    val completedStepId: String? = null,
    val activatedStepId: String? = null,
) {
    val advanced: Boolean
        get() = completedStepId != null || activatedStepId != null
}

data class AppealCompletionProgress(
    val ratio: Float,
    val percentage: Int,
    val counts: AppealStepCounts,
)

fun appealStepCounts(steps: List<AppealStep>): AppealStepCounts =
    AppealStepCounts(
        totalCount = steps.size,
        completedCount = steps.count { it.state == AppealStepState.COMPLETED },
    )

fun appealStepStatusLabel(state: AppealStepState): String = when (state) {
    AppealStepState.PENDING -> "Pending"
    AppealStepState.ACTIVE -> "In Progress"
    AppealStepState.COMPLETED -> "Completed"
}

fun appealStepStatusLabel(
    step: AppealStep,
    stepNumber: Int? = null,
    totalSteps: Int? = null,
): String {
    val base = appealStepStatusLabel(step.state)
    val index = stepNumber?.takeIf { it > 0 }
    val total = totalSteps?.takeIf { it > 0 }
    return when {
        index != null && total != null && index <= total ->
            "Step $index of $total · $base"
        index != null -> "Step $index · $base"
        else -> base
    }
}

/**
 * Advances the active step (or activates the first pending step when none is
 * active). The single-active invariant is enforced on the returned list.
 */
fun advanceAppealStep(
    steps: List<AppealStep>,
    currentDate: LocalDate,
): AppealStepAdvanceResult {
    if (steps.isEmpty()) return AppealStepAdvanceResult(steps = emptyList())

    val firstActiveIndex = steps.indexOfFirst { it.state == AppealStepState.ACTIVE }
    val normalized = steps.mapIndexed { index, step ->
        if (step.state == AppealStepState.ACTIVE && index != firstActiveIndex) {
            step.copy(state = AppealStepState.PENDING)
        } else {
            step
        }
    }

    if (firstActiveIndex == -1) {
        val nextPendingIndex = normalized.indexOfFirst {
            it.state == AppealStepState.PENDING
        }
        if (nextPendingIndex == -1) {
            return AppealStepAdvanceResult(steps = normalized)
        }
        val activated = normalized[nextPendingIndex].copy(
            state = AppealStepState.ACTIVE,
        )
        val updated = normalized.mapIndexed { index, step ->
            if (index == nextPendingIndex) activated else step
        }
        return AppealStepAdvanceResult(
            steps = updated,
            activatedStepId = activated.id,
        )
    }

    val current = normalized[firstActiveIndex]
    val completedStep = current.copy(
        state = AppealStepState.COMPLETED,
        completedDate = current.completedDate ?: currentDate,
    )
    val nextPendingIndex = (firstActiveIndex + 1 until normalized.size)
        .firstOrNull { normalized[it].state == AppealStepState.PENDING }
    val updated = normalized.mapIndexed { index, step ->
        when (index) {
            firstActiveIndex -> completedStep
            nextPendingIndex -> step.copy(state = AppealStepState.ACTIVE)
            else -> step
        }
    }
    return AppealStepAdvanceResult(
        steps = updated,
        completedStepId = completedStep.id,
        activatedStepId = nextPendingIndex?.let { normalized[it].id },
    )
}

/**
 * Completes a specific step and activates the next pending step. Any other
 * active step is demoted so the returned list has at most one active step.
 */
fun completeAppealStep(
    steps: List<AppealStep>,
    stepId: String,
    completedDate: LocalDate,
): AppealStepAdvanceResult {
    val targetIndex = steps.indexOfFirst { it.id == stepId }
    if (targetIndex == -1) return AppealStepAdvanceResult(steps = steps)
    if (steps[targetIndex].state == AppealStepState.COMPLETED) {
        return AppealStepAdvanceResult(steps = steps)
    }

    val nextPendingIndex = (targetIndex + 1 until steps.size)
        .firstOrNull { steps[it].state == AppealStepState.PENDING }
    val updated = steps.mapIndexed { index, step ->
        when {
            index == targetIndex -> step.copy(
                state = AppealStepState.COMPLETED,
                completedDate = completedDate,
            )
            index == nextPendingIndex -> step.copy(state = AppealStepState.ACTIVE)
            step.state == AppealStepState.ACTIVE -> step.copy(
                state = AppealStepState.PENDING,
            )
            else -> step
        }
    }
    return AppealStepAdvanceResult(
        steps = updated,
        completedStepId = steps[targetIndex].id,
        activatedStepId = nextPendingIndex?.let { steps[it].id },
    )
}

fun appealCompletionRatio(steps: List<AppealStep>): AppealCompletionProgress {
    val counts = appealStepCounts(steps)
    if (counts.totalCount == 0) {
        return AppealCompletionProgress(ratio = 0f, percentage = 0, counts = counts)
    }
    val ratio = (counts.completedCount.toFloat() / counts.totalCount.toFloat())
        .coerceIn(0f, 1f)
    return AppealCompletionProgress(
        ratio = ratio,
        percentage = (ratio * 100f).roundToInt().coerceIn(0, 100),
        counts = counts,
    )
}

fun appealStepProgressLabel(counts: AppealStepCounts): String {
    if (counts.totalCount == 0) return "No steps configured"
    if (counts.isAllCompleted) {
        val noun = if (counts.totalCount == 1) "step" else "steps"
        return "All ${counts.totalCount} $noun completed"
    }
    return "Completed ${counts.completedCount} of ${counts.totalCount} " +
        "(${counts.remainingCount} remaining)"
}
