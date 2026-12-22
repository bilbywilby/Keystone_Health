package com.keystone.health.ui.v13

// Charity-Care Screener: model container and UI handoff logic.
// Pure Kotlin/JDK model boundary; Compose UI integration handled separately.

import java.time.Instant

data class CharityCareScreenerUiState(
    val householdSize: Int = 1,
    val annualIncomeCents: Long = 0L,
    val hospitalType: HospitalType = HospitalType.UNKNOWN,
    val showChecklist: Boolean = false,
    val showLetter: Boolean = false
)

object CharityCareUiHandoff {
    /** Return the checklist IDs and letter template key for the given estimate. */
    fun handoff(estimate: CharityCareEstimate) = pair(
        estimate.checklistIds,
        estimate.letterTemplateKey
    )

    /** Return the 501(r) scope note text. */
    fun fiftyOneRScopeNote: String =
        "26 U.S.C. § 501(r) applies to nonprofit hospitals; see FAP policy for extraordinary collection action moratorium during eligibility screening."
}