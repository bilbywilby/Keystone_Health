package com.keystone.health.core.domain

/**
 * Where a PA Medicaid appeal sits.
 *
 * [PLAN_GRIEVANCE_DECIDED] must be paired with a [GrievanceDecision] before a
 * fair hearing can be requested.
 */
enum class GrievanceStage {
    NOT_STARTED,
    PLAN_GRIEVANCE_PENDING,
    PLAN_GRIEVANCE_DECIDED,
    FAIR_HEARING_REQUESTED,
    FAIR_HEARING_SCHEDULED,
    DECISION_ISSUED,
}

enum class GrievanceDecision {
    PENDING,
    APPROVED,
    PARTIALLY_APPROVED,
    DENIED,
}

/** Forum that hears a PA Medicaid fair hearing. [UNKNOWN] until sourced. */
enum class HearingForum {
    DHS_BUREAU_OF_HEARINGS_AND_APPEALS,
    OAH,
    OTHER,
    UNKNOWN,
}

/**
 * Fair-hearing outcome from the member's perspective:
 * [DENIAL_AFFIRMED] means the plan's denial stood.
 */
enum class HearingOutcome {
    PENDING,
    DENIAL_AFFIRMED,
    DENIAL_REVERSED,
    PARTIALLY_REVERSED,
    DISMISSED,
    WITHDRAWN,
}
