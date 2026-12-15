package com.keystone.health.core.domain

/**
 * Jurisdiction routing: which appeal tracks apply to a member's plan.
 *
 * Product logic for the Pennsylvania ruleset, not legal advice. Every rule is
 * a design decision that counsel must confirm, and the router never marks a
 * track [TrackDecision.Applicable] when a required fact is missing -- it
 * returns [TrackDecision.Indeterminate] with the exact facts needed.
 */
enum class AppealTrack {
    /** The plan's own internal appeal -- available to every plan. */
    PLAN_INTERNAL_APPEAL,

    /** PID commercial external review (fully insured PA plans). */
    STATE_EXTERNAL_REVIEW,

    /** MA/CHIP managed-care external grievance review (separate from PID). */
    MEDICAID_EXTERNAL_GRIEVANCE,

    /** PA DHS fair hearing for Medicaid/CHIP. */
    STATE_FAIR_HEARING,

    /** Federal external review for self-funded/ERISA plans (eligibility to verify). */
    FEDERAL_EXTERNAL_REVIEW,

    /** Federal patient-provider dispute resolution for uninsured/self-pay GFE disputes. */
    FEDERAL_PPDR,
}

/** Why a denial was issued; PID external review only covers clinical bases. */
enum class DenialBasis {
    MEDICAL_NECESSITY,
    BENEFIT_EXCLUSION,
    ADMINISTRATIVE,

    /** The notice mixes clinical and non-clinical bases across service lines. */
    MIXED,
    UNKNOWN,
}

sealed interface TrackDecision {
    val track: AppealTrack

    data class Applicable(
        override val track: AppealTrack,
        val note: String = "",
    ) : TrackDecision

    data class Excluded(
        override val track: AppealTrack,
        val reason: String,
    ) : TrackDecision

    data class Indeterminate(
        override val track: AppealTrack,
        val needs: List<String>,
    ) : TrackDecision
}

data class ScopingAnswers(
    val planType: PlanType = PlanType.UNKNOWN,
    val selfFunded: Boolean? = null,
    val managedCare: Boolean? = null,
    val issuingStateCode: String? = null,
    val internalAppealExhausted: Boolean? = null,
    val denialBasis: DenialBasis? = null,
    val uninsuredSelfPay: Boolean? = null,
) {
    init {
        require(issuingStateCode == null || issuingStateCode.length == 2) {
            "issuingStateCode must be a two-letter code"
        }
    }
}

private const val PA = "PA"

fun routeCoverage(answers: ScopingAnswers): List<TrackDecision> {
    val missingCore = buildList {
        if (answers.planType == PlanType.UNKNOWN) add("plan type")
        if (answers.selfFunded == null) add("self-funded status")
        if (answers.issuingStateCode == null) add("issuing state")
    }
    if (missingCore.isNotEmpty()) {
        return AppealTrack.entries.map { TrackDecision.Indeterminate(it, missingCore) }
    }

    val decisions = mutableListOf<TrackDecision>()
    decisions += TrackDecision.Applicable(
        AppealTrack.PLAN_INTERNAL_APPEAL,
        "every plan must offer an internal appeal",
    )

    val inPennsylvania = answers.issuingStateCode.equals(PA, ignoreCase = true)

    if (!inPennsylvania) {
        for (track in listOf(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
            AppealTrack.STATE_FAIR_HEARING,
        )) {
            decisions += TrackDecision.Excluded(
                track,
                "the policy was not issued in Pennsylvania; this ruleset is PA-specific",
            )
        }
    } else {
        when (answers.planType) {
            PlanType.MEDICAID_MANAGED_CARE, PlanType.CHIP -> {
                decisions += TrackDecision.Excluded(
                    AppealTrack.STATE_EXTERNAL_REVIEW,
                    "Medicaid/CHIP use their MCO external grievance process, not PID commercial review",
                )
                when (answers.managedCare) {
                    true -> {
                        decisions += TrackDecision.Applicable(
                            AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                            "MA/CHIP managed care external grievance review",
                        )
                        if (answers.planType == PlanType.CHIP) {
                            decisions += TrackDecision.Indeterminate(
                                AppealTrack.STATE_FAIR_HEARING,
                                listOf("CHIP fair-hearing eligibility (unconfirmed)"),
                            )
                        } else {
                            decisions += TrackDecision.Applicable(
                                AppealTrack.STATE_FAIR_HEARING,
                                "PA Medicaid fair hearing through DHS",
                            )
                        }
                    }
                    false -> {
                        decisions += TrackDecision.Indeterminate(
                            AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                            listOf("fee-for-service grievance path (unverified)"),
                        )
                        decisions += TrackDecision.Indeterminate(
                            AppealTrack.STATE_FAIR_HEARING,
                            listOf("fee-for-service hearing path (unverified)"),
                        )
                    }
                    null -> {
                        decisions += TrackDecision.Indeterminate(
                            AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                            listOf("managed care vs fee-for-service"),
                        )
                        decisions += TrackDecision.Indeterminate(
                            AppealTrack.STATE_FAIR_HEARING,
                            listOf("managed care vs fee-for-service"),
                        )
                    }
                }
            }
            PlanType.COMMERCIAL -> {
                decisions += TrackDecision.Excluded(
                    AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                    "not a Medicaid/CHIP plan",
                )
                decisions += TrackDecision.Excluded(
                    AppealTrack.STATE_FAIR_HEARING,
                    "fair hearings are for Medicaid/CHIP",
                )
                if (answers.selfFunded == true) {
                    decisions += TrackDecision.Excluded(
                        AppealTrack.STATE_EXTERNAL_REVIEW,
                        "self-funded employer plans are outside PID external review",
                    )
                    decisions += TrackDecision.Indeterminate(
                        AppealTrack.FEDERAL_EXTERNAL_REVIEW,
                        listOf("federal external review eligibility (verify)"),
                    )
                } else {
                    decisions += TrackDecision.Excluded(
                        AppealTrack.FEDERAL_EXTERNAL_REVIEW,
                        "fully insured plans use the state process",
                    )
                    decisions += stateExternalReviewDecision(answers)
                }
            }
            PlanType.UNKNOWN -> Unit
        }
    }

    when (answers.uninsuredSelfPay) {
        true -> decisions += TrackDecision.Applicable(
            AppealTrack.FEDERAL_PPDR,
            "uninsured/self-pay Good Faith Estimate dispute",
        )
        false -> decisions += TrackDecision.Excluded(
            AppealTrack.FEDERAL_PPDR,
            "insured claims use plan appeals and IDR, not patient-provider dispute resolution",
        )
        null -> decisions += TrackDecision.Indeterminate(
            AppealTrack.FEDERAL_PPDR,
            listOf("uninsured/self-pay status"),
        )
    }

    return decisions
}

private fun stateExternalReviewDecision(answers: ScopingAnswers): TrackDecision {
    val needs = buildList {
        if (answers.internalAppealExhausted == null) add("internal appeal exhaustion")
        if (answers.denialBasis == null) add("denial basis")
    }
    if (needs.isNotEmpty()) {
        return TrackDecision.Indeterminate(AppealTrack.STATE_EXTERNAL_REVIEW, needs)
    }
    if (answers.internalAppealExhausted != true) {
        return TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("internal appeal exhausted (currently not)"),
        )
    }
    return when (answers.denialBasis) {
        DenialBasis.MEDICAL_NECESSITY -> TrackDecision.Applicable(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            "fully insured PA commercial plan, appeal exhausted, clinical denial",
        )
        DenialBasis.UNKNOWN -> TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("denial basis (medical necessity vs. benefit/administrative)"),
        )
        DenialBasis.MIXED -> TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("clinical vs. non-clinical line split"),
        )
        else -> TrackDecision.Excluded(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            "PID external review covers clinical denials (necessity, setting, level of care), not benefit or administrative denials",
        )
    }
}
