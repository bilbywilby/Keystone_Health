package com.keystone.health.core.data.model

import java.time.LocalDate

/**
 * Canonical claim lifecycle. This is the only ClaimStage definition in the
 * project; older names (SUBMITTED, ADJUDICATED, DENIED, APPEALED) are retired.
 */
enum class ClaimStage {
    INTAKE,
    AUDIT_IN_PROGRESS,
    PAID_OR_DENIED,
    APPEAL_FILED,
    RESOLVED,
}

/**
 * One adjudicated service line.
 *
 * Amounts are integer cents and are line totals. They may be negative for
 * adjustments or credits; ingestion validates the source data.
 */
data class ClaimLineItem(
    val cptCode: String,
    val description: String,
    val billedAmountCents: Long,
    val allowedAmountCents: Long,
    val payerPaidCents: Long,
    val patientResponsibilityCents: Long,
    val units: Int = 1,
    val dateOfService: LocalDate? = null,
) {
    init {
        require(cptCode.isNotBlank()) { "cptCode must not be blank" }
        require(description.isNotBlank()) { "description must not be blank" }
        require(units > 0) { "units must be positive" }
    }
}

/**
 * A claim header plus its service lines.
 *
 * [isResolved] is derived from [stage]; there is no independent mutable flag
 * that can disagree with the lifecycle.
 */
data class ClaimRecord(
    val id: String,
    val title: String,
    val carrierName: String,
    val planType: String,
    val paCounty: String,
    val denialCode: String?,
    val stage: ClaimStage,
    val totalAllowedCents: Long,
    val lineItems: List<ClaimLineItem> = emptyList(),
) {
    val isResolved: Boolean
        get() = stage == ClaimStage.RESOLVED

    val normalizedDenialCode: String?
        get() = denialCode?.trim()?.uppercase()?.takeIf { it.isNotEmpty() }

    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(paCounty.isNotBlank()) { "paCounty must not be blank" }
    }
}

/**
 * Validates a National Provider Identifier (10 digits, Luhn check with the
 * 80840 prefix required by the NPI standard).
 */
fun isValidNpi(npi: String): Boolean {
    if (!npi.matches(Regex("\\d{10}"))) return false
    val digits = "80840$npi"
    var sum = 0
    var double = false
    for (index in digits.indices.reversed()) {
        var value = digits[index].digitToInt()
        if (double) {
            value *= 2
            if (value > 9) value -= 9
        }
        sum += value
        double = !double
    }
    return sum % 10 == 0
}

/**
 * A provider directory record. [lastVerifiedDate] is null when the directory
 * has never been verified; callers must show that state rather than assume it.
 */
data class ProviderRecord(
    val id: String,
    val name: String,
    val specialty: String,
    val npi: String,
    val inNetwork: Boolean,
    val paCounty: String,
    val lastVerifiedDate: LocalDate? = null,
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(name.isNotBlank()) { "name must not be blank" }
        require(isValidNpi(npi)) { "npi must be a valid 10-digit NPI" }
        require(paCounty.isNotBlank()) { "paCounty must not be blank" }
    }
}

/** One and only one state per appeal step; ACTIVE and COMPLETED are exclusive. */
enum class AppealStepState {
    PENDING,
    ACTIVE,
    COMPLETED,
}

data class AppealStep(
    val id: String,
    val title: String,
    val state: AppealStepState = AppealStepState.PENDING,
    val completedDate: LocalDate? = null,
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(title.isNotBlank()) { "title must not be blank" }
        require(completedDate == null || state == AppealStepState.COMPLETED) {
            "completedDate requires COMPLETED state"
        }
    }
}

/**
 * An appeal header plus its ordered steps.
 *
 * [noticeDate] is a LocalDate; [noticeDateIso] is a display/JSON convenience.
 * There is no variance field: the live claim variance is joined from
 * ClaimRecord by [claimId].
 */
data class AppealRecord(
    val id: String,
    val claimId: String,
    val denialCode: String?,
    val noticeDate: LocalDate,
    val steps: List<AppealStep> = emptyList(),
    val denialReason: String? = null,
    val appealWindowNote: String? = null,
) {
    val noticeDateIso: String
        get() = noticeDate.toString()

    val isComplete: Boolean
        get() = steps.isNotEmpty() &&
            steps.all { it.state == AppealStepState.COMPLETED }
}
