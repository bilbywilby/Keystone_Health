package com.keystone.health.core.domain

/**
 * Jurisdiction routing: which appeal tracks apply to a member's plan.
 *
 * This is product logic for the Pennsylvania ruleset, not legal advice, and
 * every rule below is a design decision that counsel must confirm. The router
 * never marks a track [TrackDecision.Applicable] when a required fact is
 * missing -- missing data yields [TrackDecision.Indeterminate] with the exact
 * facts needed.
 */
enum class AppealTrack {
    PLAN_INTERNAL_APPEAL,
    STATE_EXTERNAL_REVIEW,
    STATE_FAIR_HEARING,
    FEDERAL_PPDR,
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
    val stateCode: String? = null,
    val uninsuredSelfPay: Boolean? = null,
) {
    init {
        require(stateCode == null || stateCode.length == 2) {
            "stateCode must be a two-letter code"
        }
    }
}

fun routeCoverage(answers: ScopingAnswers): List<TrackDecision> {
    val missing = buildList {
        if (answers.planType == PlanType.UNKNOWN) add("plan type")
        if (answers.selfFunded == null) add("self-funded status")
        if (answers.stateCode == null) add("state")
    }
    if (missing.isNotEmpty()) {
        return AppealTrack.entries.map { TrackDecision.Indeterminate(it, missing) }
    }

    val decisions = mutableListOf<TrackDecision>()
    decisions += TrackDecision.Applicable(
        AppealTrack.PLAN_INTERNAL_APPEAL,
        "every plan must offer an internal appeal",
    )

    val inPennsylvania = answers.stateCode?.equals("PA", ignoreCase = true) == true
    if (!inPennsylvania) {
        for (track in listOf(
            AppealTrack.STATE_EXTERNAL_REVIEW,
            AppealTrack.STATE_FAIR_HEARING,
            AppealTrack.FEDERAL_PPDR,
        )) {
            decisions += TrackDecision.Indeterminate(
                track,
                listOf("member is not in PA; this ruleset is PA-specific"),
            )
        }
        return decisions
    }

    when (answers.planType) {
        PlanType.MEDICAID_MANAGED_CARE, PlanType.CHIP -> {
            decisions += TrackDecision.Applicable(
                AppealTrack.STATE_FAIR_HEARING,
                "Medicaid/CHIP fair hearing through DHS",
            )
            decisions += TrackDecision.Excluded(
                AppealTrack.STATE_EXTERNAL_REVIEW,
                "Medicaid managed care uses the fair-hearing process, not PID external review",
            )
        }
        PlanType.COMMERCIAL -> {
            if (answers.selfFunded == true) {
                decisions += TrackDecision.Excluded(
                    AppealTrack.STATE_EXTERNAL_REVIEW,
                    "self-funded employer plans are generally outside state external review",
                )
                decisions += TrackDecision.Indeterminate(
                    AppealTrack.STATE_FAIR_HEARING,
                    listOf("Medicaid/CHIP eligibility"),
                )
            } else {
                decisions += TrackDecision.Applicable(
                    AppealTrack.STATE_EXTERNAL_REVIEW,
                    "fully insured PA commercial plan",
                )
                decisions += TrackDecision.Excluded(
                    AppealTrack.STATE_FAIR_HEARING,
                    "fair hearings apply to Medicaid/CHIP, not commercial plans",
                )
            }
        }
        PlanType.UNKNOWN -> Unit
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
