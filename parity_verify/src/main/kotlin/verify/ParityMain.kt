package verify

import com.keystone.health.core.domain.AppealTrack
import com.keystone.health.core.domain.PlanType
import com.keystone.health.core.domain.ScopingAnswers
import com.keystone.health.core.domain.TrackDecision
import com.keystone.health.core.domain.routeCoverage
import com.keystone.health.feature.parity.NormalizedOutcome
import com.keystone.health.feature.parity.ParityTestRunner
import com.keystone.health.feature.parity.RouterEvaluator
import java.nio.file.Path

private fun token(raw: String?): String? =
    raw?.trim()?.uppercase()?.takeIf { it.isNotEmpty() && it != "0" && it != "1" }

fun main(args: Array<String>) {
    val vectorPath = Path.of(args.firstOrNull() ?: "parity_verify/fixtures/routing_vectors.vectors")

    val evaluator = RouterEvaluator { _, rawFields, inputs ->
        // Only the facts this fixture carries; everything else stays unknown.
        val answers = ScopingAnswers(
            planType = when (token(rawFields["market"])) {
                "MEDICAID" -> PlanType.MEDICAID_MANAGED_CARE
                "CHIP" -> PlanType.CHIP
                "COMMERCIAL" -> PlanType.COMMERCIAL
                else -> PlanType.UNKNOWN
            },
            selfFunded = when (token(rawFields["funding"])) {
                "SELF_FUNDED" -> true
                "FULLY_INSURED" -> false
                else -> null
            },
            issuingStateCode = token(rawFields["issuing_state"]),
        )

        val federal = routeCoverage(answers).first { it.track == AppealTrack.FEDERAL_EXTERNAL_REVIEW }
        val status = when (federal) {
            is TrackDecision.Applicable -> "Eligible"
            is TrackDecision.Excluded -> "NotEligible"
            is TrackDecision.Indeterminate -> "Indeterminate"
        }

        val exhaustion = if (inputs.deemedExhaustedToken in setOf("TRUE", "DEEMED_EXHAUSTED")) {
            "DeemedExhausted"
        } else {
            "Indeterminate"
        }
        val waived = when (inputs.internalWaivedToken) {
            "TRUE", "WAIVED" -> "Applicable"
            "FALSE" -> "NotApplicable"
            else -> "Indeterminate"
        }
        val expedited = when (inputs.expeditedRequestedToken) {
            "TRUE" -> "Requested"
            "FALSE" -> "NotRequested"
            else -> "Indeterminate"
        }

        val allUnresolved = inputs.deemedExhaustedToken == null &&
            inputs.expeditedRequestedToken == null &&
            inputs.internalWaivedToken == null
        val reason = when {
            allUnresolved && rawFields.isNotEmpty() -> "UNRESOLVED_FLAG"
            waived == "Applicable" && rawFields.containsKey("appeal.internal.waived") -> "NESTED_WAIVED"
            expedited == "Requested" -> "EXPEDITED_RULE"
            exhaustion != "Indeterminate" -> "EXHAUSTION_RULE"
            else -> "FLAT_FALLBACK"
        }

        NormalizedOutcome(
            status = status,
            exhaustion = exhaustion,
            waived = waived,
            expedited = expedited,
            reasonCode = reason,
        )
    }

    val report = ParityTestRunner(evaluator).runFromPath(vectorPath)
    println(report.formatReport())
    check(report.totalCases == 2) { "expected 2 cases, got ${report.totalCases}" }
    check(report.allPassed) { "parity suite failed" }
    println("OK: parity runner passed ${report.passedCases}/${report.totalCases} cases")
}
