package com.keystone.health.core.domain

/**
 * Jurisdiction routing: which appeal tracks apply to a member's plan.
 *
 * Product logic for the Pennsylvania ruleset, not legal advice. Every rule is
 * a design decision that counsel must confirm, and the router never marks a
 * track [TrackDecision.Applicable] when a required fact is missing -- it
 * returns [TrackDecision.Indeterminate] with the exact facts needed. The
 * result always contains exactly one decision per [AppealTrack].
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

    /** Federal ACA external review (29 CFR 2590.715-2719), typically self-funded plans. */
    FEDERAL_EXTERNAL_REVIEW,

    /** Federal patient-provider dispute resolution for uninsured/self-pay GFE disputes. */
    FEDERAL_PPDR,
}

/** Why a denial was issued; external review only covers certain determinations. */
enum class DenialBasis {
    MEDICAL_NECESSITY,
    BENEFIT_EXCLUSION,
    ADMINISTRATIVE,
    ELIGIBILITY,
    BENEFIT_LIMIT,
    NSA_COST_SHARING,
    RESCISSION,

    /** The notice mixes clinical and non-clinical bases across service lines. */
    MIXED,
    UNKNOWN,
}

enum class ExhaustionStatus {
    EXHAUSTED,
    DEEMED_EXHAUSTED,
    NOT_EXHAUSTED,
    UNKNOWN,
}

enum class GrandfatheredStatus {
    NON_GRANDFATHERED,
    GRANDFATHERED,
    UNKNOWN,
}

enum class PlanSponsorType {
    PRIVATE_ERISA,
    NON_FEDERAL_GOVERNMENTAL,
    CHURCH_PLAN,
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
    val exhaustion: ExhaustionStatus? = null,
    val denialBasis: DenialBasis? = null,
    val uninsuredSelfPay: Boolean? = null,
    val grandfatheredStatus: GrandfatheredStatus? = null,
    val planSponsorType: PlanSponsorType? = null,
    val voluntaryExternalReviewOffered: Boolean? = null,
) {
    init {
        require(issuingStateCode == null || issuingStateCode.length == 2) {
            "issuingStateCode must be a two-letter code"
        }
    }
}

private const val PA = "PA"

private val ELIGIBLE_FEDERAL_BASES = setOf(
    DenialBasis.MEDICAL_NECESSITY,
    DenialBasis.NSA_COST_SHARING,
    DenialBasis.RESCISSION,
)

fun routeCoverage(answers: ScopingAnswers): List<TrackDecision> {
    val missingCore = buildList {
        if (answers.planType == PlanType.UNKNOWN) add("plan type")
        if (answers.selfFunded == null) add("self-funded status")
        if (answers.issuingStateCode == null) add("issuing state")
    }
    if (missingCore.isNotEmpty()) {
        return AppealTrack.entries.map { TrackDecision.Indeterminate(it, missingCore) }
    }

    val decisions = linkedMapOf<AppealTrack, TrackDecision>()
    decisions[AppealTrack.PLAN_INTERNAL_APPEAL] = TrackDecision.Applicable(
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
            decisions[track] = TrackDecision.Excluded(
                track,
                "the policy was not issued in Pennsylvania; this ruleset is PA-specific",
            )
        }
    } else {
        routePennsylvaniaTracks(answers, decisions)
    }

    decisions[AppealTrack.FEDERAL_EXTERNAL_REVIEW] = federalExternalReviewDecision(answers)
    decisions[AppealTrack.FEDERAL_PPDR] = ppdrDecision(answers)

    return AppealTrack.entries.map { track ->
        decisions[track] ?: TrackDecision.Indeterminate(track, listOf("not evaluated"))
    }
}

private fun routePennsylvaniaTracks(
    answers: ScopingAnswers,
    decisions: MutableMap<AppealTrack, TrackDecision>,
) {
    when (answers.planType) {
        PlanType.MEDICAID_MANAGED_CARE, PlanType.CHIP -> {
            decisions[AppealTrack.STATE_EXTERNAL_REVIEW] = TrackDecision.Excluded(
                AppealTrack.STATE_EXTERNAL_REVIEW,
                "Medicaid/CHIP use their MCO external grievance process, not PID commercial review",
            )
            when (answers.managedCare) {
                true -> {
                    decisions[AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE] = TrackDecision.Applicable(
                        AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                        "MA/CHIP managed care external grievance review",
                    )
                    decisions[AppealTrack.STATE_FAIR_HEARING] =
                        if (answers.planType == PlanType.CHIP) {
                            TrackDecision.Indeterminate(
                                AppealTrack.STATE_FAIR_HEARING,
                                listOf("CHIP fair-hearing eligibility (unconfirmed)"),
                            )
                        } else {
                            TrackDecision.Applicable(
                                AppealTrack.STATE_FAIR_HEARING,
                                "PA Medicaid fair hearing through DHS",
                            )
                        }
                }
                false -> {
                    decisions[AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE] = TrackDecision.Indeterminate(
                        AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                        listOf("fee-for-service grievance path (unverified)"),
                    )
                    decisions[AppealTrack.STATE_FAIR_HEARING] = TrackDecision.Indeterminate(
                        AppealTrack.STATE_FAIR_HEARING,
                        listOf("fee-for-service hearing path (unverified)"),
                    )
                }
                null -> {
                    decisions[AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE] = TrackDecision.Indeterminate(
                        AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                        listOf("managed care vs fee-for-service"),
                    )
                    decisions[AppealTrack.STATE_FAIR_HEARING] = TrackDecision.Indeterminate(
                        AppealTrack.STATE_FAIR_HEARING,
                        listOf("managed care vs fee-for-service"),
                    )
                }
            }
        }
        PlanType.COMMERCIAL -> {
            decisions[AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE] = TrackDecision.Excluded(
                AppealTrack.MEDICAID_EXTERNAL_GRIEVANCE,
                "not a Medicaid/CHIP plan",
            )
            decisions[AppealTrack.STATE_FAIR_HEARING] = TrackDecision.Excluded(
                AppealTrack.STATE_FAIR_HEARING,
                "fair hearings are for Medicaid/CHIP",
            )
            if (answers.selfFunded == true) {
                decisions[AppealTrack.STATE_EXTERNAL_REVIEW] = TrackDecision.Excluded(
                    AppealTrack.STATE_EXTERNAL_REVIEW,
                    "self-funded employer plans are outside PID external review",
                )
            } else {
                decisions[AppealTrack.STATE_EXTERNAL_REVIEW] = stateExternalReviewDecision(answers)
            }
        }
        PlanType.UNKNOWN -> Unit
    }
}

private fun stateExternalReviewDecision(answers: ScopingAnswers): TrackDecision {
    val needs = buildList {
        if (answers.exhaustion == null) add("internal appeal exhaustion")
        if (answers.denialBasis == null) add("denial basis")
    }
    if (needs.isNotEmpty()) {
        return TrackDecision.Indeterminate(AppealTrack.STATE_EXTERNAL_REVIEW, needs)
    }
    if (answers.exhaustion != ExhaustionStatus.EXHAUSTED &&
        answers.exhaustion != ExhaustionStatus.DEEMED_EXHAUSTED
    ) {
        return TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("internal appeal exhausted (currently ${answers.exhaustion})"),
        )
    }
    return when (answers.denialBasis) {
        DenialBasis.MEDICAL_NECESSITY -> TrackDecision.Applicable(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            "fully insured PA commercial plan, appeal exhausted, clinical denial",
        )
        DenialBasis.BENEFIT_EXCLUSION,
        DenialBasis.ADMINISTRATIVE,
        DenialBasis.ELIGIBILITY,
        DenialBasis.BENEFIT_LIMIT,
        -> TrackDecision.Excluded(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            "PID external review covers clinical denials, not benefit, eligibility or administrative denials",
        )
        DenialBasis.NSA_COST_SHARING,
        DenialBasis.RESCISSION,
        -> TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("whether PID external review covers this determination type"),
        )
        DenialBasis.MIXED -> TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("clinical vs. non-clinical line split"),
        )
        DenialBasis.UNKNOWN -> TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("denial basis (medical necessity vs. benefit/administrative)"),
        )
        null -> TrackDecision.Indeterminate(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            listOf("denial basis"),
        )
    }
}

private fun federalExternalReviewDecision(answers: ScopingAnswers): TrackDecision {
    val track = AppealTrack.FEDERAL_EXTERNAL_REVIEW

    if (answers.planType != PlanType.COMMERCIAL) {
        return TrackDecision.Excluded(
            track,
            "Medicaid/CHIP use the state grievance and fair-hearing process",
        )
    }
    if (answers.selfFunded != true) {
        return TrackDecision.Excluded(
            track,
            "the issuing state's external review process implements the federal standard for fully insured plans",
        )
    }

    val needs = buildList {
        if (answers.grandfatheredStatus == null ||
            answers.grandfatheredStatus == GrandfatheredStatus.UNKNOWN
        ) {
            add("grandfathered status")
        }
        if (answers.planSponsorType == null || answers.planSponsorType == PlanSponsorType.UNKNOWN) {
            add("plan sponsor type (ERISA vs governmental/church)")
        }
        if (answers.denialBasis == null) add("denial basis")
        if (answers.exhaustion == null) add("internal appeal exhaustion / deemed exhaustion")
    }
    if (needs.isNotEmpty()) {
        return TrackDecision.Indeterminate(track, needs)
    }

    if (answers.grandfatheredStatus == GrandfatheredStatus.GRANDFATHERED) {
        return when (answers.voluntaryExternalReviewOffered) {
            true -> TrackDecision.Applicable(
                track,
                "grandfathered plan voluntarily offers external review per its SPD",
            )
            false -> TrackDecision.Excluded(
                track,
                "grandfathered plans are exempt from the ACA external review mandate",
            )
            null -> TrackDecision.Indeterminate(
                track,
                listOf("voluntary external review terms in the SPD"),
            )
        }
    }

    if (answers.planSponsorType == PlanSponsorType.CHURCH_PLAN) {
        return TrackDecision.Indeterminate(
            track,
            listOf("church plan applicability to federal external review"),
        )
    }

    when (answers.denialBasis) {
        DenialBasis.ELIGIBILITY,
        DenialBasis.BENEFIT_EXCLUSION,
        DenialBasis.ADMINISTRATIVE,
        DenialBasis.BENEFIT_LIMIT,
        -> return TrackDecision.Excluded(
            track,
            "eligibility and benefit determinations are outside the federal external review process",
        )
        DenialBasis.MIXED -> return TrackDecision.Indeterminate(
            track,
            listOf("clinical vs. non-clinical line split"),
        )
        DenialBasis.UNKNOWN -> return TrackDecision.Indeterminate(
            track,
            listOf("denial basis (clinical, NSA or rescission vs. eligibility)"),
        )
        else -> Unit
    }

    return when (answers.exhaustion) {
        ExhaustionStatus.EXHAUSTED, ExhaustionStatus.DEEMED_EXHAUSTED -> TrackDecision.Applicable(
            track,
            "non-grandfathered plan with an eligible determination and an exhausted appeal",
        )
        ExhaustionStatus.NOT_EXHAUSTED -> TrackDecision.Excluded(
            track,
            "internal appeal not exhausted and no deemed-exhaustion exception established",
        )
        ExhaustionStatus.UNKNOWN -> TrackDecision.Indeterminate(
            track,
            listOf("internal appeal exhaustion / deemed exhaustion"),
        )
        null -> TrackDecision.Indeterminate(
            track,
            listOf("internal appeal exhaustion / deemed exhaustion"),
        )
    }
}

private fun ppdrDecision(answers: ScopingAnswers): TrackDecision =
    when (answers.uninsuredSelfPay) {
        true -> TrackDecision.Applicable(
            AppealTrack.FEDERAL_PPDR,
            "uninsured/self-pay Good Faith Estimate dispute",
        )
        false -> TrackDecision.Excluded(
            AppealTrack.FEDERAL_PPDR,
            "insured claims use plan appeals and IDR, not patient-provider dispute resolution",
        )
        null -> TrackDecision.Indeterminate(
            AppealTrack.FEDERAL_PPDR,
            listOf("uninsured/self-pay status"),
        )
    }
