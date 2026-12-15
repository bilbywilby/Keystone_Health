package verify

import com.keystone.health.core.data.model.ClaimLineItem
import com.keystone.health.core.data.model.ClaimRecord
import com.keystone.health.core.data.model.ClaimStage
import com.keystone.health.core.data.model.ProviderRecord
import com.keystone.health.core.data.model.isValidNpi
import com.keystone.health.feature.claims.AppealReadinessTier
import com.keystone.health.feature.claims.ClaimCardTone
import com.keystone.health.feature.claims.claimAppealReadiness
import com.keystone.health.feature.claims.claimCardStyle
import com.keystone.health.feature.claims.claimVarianceMap
import com.keystone.health.feature.claims.eobBalanceSummary
import com.keystone.health.feature.claims.filterClaims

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

private fun line(
    cpt: String = "97110",
    description: String = "Therapeutic Exercise",
    billed: Long = 0L,
    allowed: Long = 0L,
    paid: Long = 0L,
    patient: Long = 0L,
): ClaimLineItem = ClaimLineItem(
    cptCode = cpt,
    description = description,
    billedAmountCents = billed,
    allowedAmountCents = allowed,
    payerPaidCents = paid,
    patientResponsibilityCents = patient,
)

private fun claim(
    id: String = "CLM-1",
    title: String = "Claim $id",
    carrier: String = "Highmark",
    plan: String = "PPO",
    county: String = "Lehigh",
    denialCode: String? = "CO-50",
    stage: ClaimStage = ClaimStage.PAID_OR_DENIED,
    headerAllowed: Long = 0L,
    lines: List<ClaimLineItem> = emptyList(),
): ClaimRecord = ClaimRecord(
    id = id,
    title = title,
    carrierName = carrier,
    planType = plan,
    paCounty = county,
    denialCode = denialCode,
    stage = stage,
    totalAllowedCents = headerAllowed,
    lineItems = lines,
)

fun main() {
    // NPI validation
    check(isValidNpi("1234567893"), "valid NPI accepted")
    check(!isValidNpi("1234567890"), "invalid NPI rejected")
    check(!isValidNpi("123456789"), "short NPI rejected")
    checkFails("ProviderRecord rejects an invalid NPI") {
        ProviderRecord(
            id = "p1",
            name = "Provider",
            specialty = "Rehab",
            npi = "1234567890",
            inNetwork = true,
            paCounty = "Lehigh",
        )
    }

    // Derived claim fields
    check(claim(stage = ClaimStage.RESOLVED).isResolved, "resolved derives from stage")
    check(!claim(stage = ClaimStage.APPEAL_FILED).isResolved, "unresolved derives from stage")
    check(claim(denialCode = " co-50 ").normalizedDenialCode == "CO-50", "denial normalized")

    // EOB balance: fully allocated
    val balanced = claim(
        headerAllowed = 12_000L,
        lines = listOf(
            line(billed = 10_000L, allowed = 8_000L, paid = 6_000L, patient = 2_000L),
            line(billed = 5_000L, allowed = 4_000L, paid = 3_000L, patient = 1_000L),
        ),
    )
    val eob = eobBalanceSummary(balanced)
    check(eob.lineItemCount == 2, "eob line count")
    check(eob.totalBilledCents == 15_000L, "eob billed")
    check(eob.totalAllowedCents == 12_000L, "eob allowed")
    check(eob.totalPlanPaidCents == 9_000L, "eob plan paid")
    check(eob.totalPatientResponsibilityCents == 3_000L, "eob patient")
    check(eob.totalWriteOffCents == 3_000L, "eob write-off")
    check(eob.unallocatedCents == 0L, "eob unallocated")
    check(eob.headerVsLinesDeltaCents == 0L, "eob header vs lines")
    check(eob.isReconciled, "eob reconciled")

    // EOB balance: header mismatch and over-allocation
    val mismatched = claim(
        headerAllowed = 20_000L,
        lines = listOf(line(billed = 18_000L, allowed = 15_000L, paid = 10_000L, patient = 3_000L)),
    )
    val mismatch = eobBalanceSummary(mismatched)
    check(mismatch.totalAllowedCents == 20_000L, "header allowed preferred")
    check(mismatch.unallocatedCents == 7_000L, "over-allocated is signed, not clamped")
    check(mismatch.headerVsLinesDeltaCents == 5_000L, "header vs lines mismatch surfaced")
    check(!mismatch.isReconciled, "mismatch not reconciled")

    // EOB balance: no line items
    val emptyEob = eobBalanceSummary(claim(headerAllowed = 15_000L))
    check(emptyEob.totalAllowedCents == 15_000L, "empty eob header allowed")
    check(emptyEob.unallocatedCents == 15_000L, "empty eob has nothing allocated")
    check(emptyEob.headerVsLinesDeltaCents == null, "empty eob has no line comparison")
    check(!emptyEob.isReconciled, "empty eob is not reconciled")

    // Filtering
    val claims = listOf(
        claim(
            id = "A",
            title = "Physical Therapy",
            county = "Lehigh",
            denialCode = "CO-50",
            lines = listOf(line(cpt = "97110")),
        ),
        claim(
            id = "B",
            title = "Ortho Follow-up",
            carrier = "Capital BC",
            county = "Northampton",
            denialCode = "CO-197",
            stage = ClaimStage.APPEAL_FILED,
        ),
        claim(
            id = "C",
            title = "Lab Panel",
            denialCode = null,
            stage = ClaimStage.RESOLVED,
        ),
    )
    check(
        filterClaims(claims, denialCodeFilter = " co-50 ").map { it.id } == listOf("A"),
        "denial filter",
    )
    check(
        filterClaims(claims, searchQuery = "97110").map { it.id } == listOf("A"),
        "line-item CPT search",
    )
    check(
        filterClaims(claims, unresolvedOnly = true).map { it.id } == listOf("A", "B"),
        "unresolved filter",
    )
    check(
        filterClaims(claims, stageFilter = ClaimStage.APPEAL_FILED).map { it.id } == listOf("B"),
        "stage filter",
    )
    check(
        filterClaims(claims, searchQuery = "northampton").map { it.id } == listOf("B"),
        "county search",
    )
    check(filterClaims(emptyList()).isEmpty(), "empty filter input")

    // Card style
    check(claimCardStyle(claims[0]).tone == ClaimCardTone.URGENT, "denied card urgent")
    check(claimCardStyle(claims[0]).isElevated, "denied card elevated")
    check(claimCardStyle(claims[1]).tone == ClaimCardTone.ATTENTION, "appeal card attention")
    check(claimCardStyle(claims[2]).tone == ClaimCardTone.RESOLVED, "resolved card")
    val paidClaim = claim(id = "P", denialCode = null)
    check(claimCardStyle(paidClaim).tone == ClaimCardTone.ACTIVE, "paid card active")
    check(!claimCardStyle(paidClaim).isElevated, "paid card flat")
    check(
        claimCardStyle(claim(stage = ClaimStage.INTAKE, denialCode = null)).tone ==
            ClaimCardTone.NEUTRAL,
        "intake card neutral",
    )

    // Appeal readiness
    val high = claimAppealReadiness(
        claim(
            headerAllowed = 55_000L,
            lines = listOf(line(billed = 140_000L, allowed = 55_000L, paid = 50_000L, patient = 5_000L)),
        ),
    )
    check(high.varianceCents == 85_000L, "readiness variance")
    check(high.readinessScore == 100, "readiness high score")
    check(high.tier == AppealReadinessTier.HIGH, "readiness high tier")
    check(high.isAppealRecommended, "readiness high recommended")

    val moderate = claimAppealReadiness(
        claim(
            denialCode = "PR-96",
            headerAllowed = 10_500L,
            lines = listOf(line(billed = 12_000L, allowed = 10_500L, paid = 10_000L, patient = 500L)),
        ),
    )
    check(moderate.varianceCents == 1_500L, "moderate variance")
    check(!moderate.meetsMinimumVarianceThreshold, "moderate below threshold")
    check(moderate.readinessScore == 45, "moderate score")
    check(moderate.tier == AppealReadinessTier.MODERATE, "moderate tier")
    check(!moderate.isAppealRecommended, "moderate not recommended")

    val noDenial = claimAppealReadiness(
        claim(
            denialCode = null,
            headerAllowed = 50_000L,
            lines = listOf(line(billed = 100_000L, allowed = 50_000L, paid = 50_000L, patient = 0L)),
        ),
    )
    check(noDenial.readinessScore == 65, "no-denial score")
    check(noDenial.tier == AppealReadinessTier.MODERATE, "no-denial tier")
    check(!noDenial.isAppealRecommended, "no-denial not recommended")

    val resolved = claimAppealReadiness(
        claim(
            stage = ClaimStage.RESOLVED,
            headerAllowed = 40_000L,
            lines = listOf(line(billed = 160_000L, allowed = 40_000L, paid = 40_000L)),
        ),
    )
    check(resolved.tier == AppealReadinessTier.NOT_APPLICABLE, "resolved not applicable")
    check(!resolved.hasActionableDenialCode, "resolved denial is not actionable")
    check(!resolved.isAppealRecommended, "resolved not recommended")
    check(resolved.varianceCents == 120_000L, "resolved keeps signed variance")

    // Variance map: duplicates keep the largest magnitude.
    val duplicateClaims = listOf(
        claim(
            id = "X",
            headerAllowed = 40_000L,
            lines = listOf(line(billed = 60_000L, allowed = 40_000L, paid = 40_000L)),
        ),
        claim(
            id = "X",
            headerAllowed = 40_000L,
            lines = listOf(line(billed = 95_000L, allowed = 40_000L, paid = 40_000L)),
        ),
    )
    check(claimVarianceMap(duplicateClaims) == mapOf("X" to 55_000L), "duplicate keeps max")
    check(claimVarianceMap(emptyList()).isEmpty(), "empty variance map")

    val negative = claim(
        id = "N",
        headerAllowed = 50_000L,
        lines = listOf(line(billed = 40_000L, allowed = 50_000L, paid = 50_000L)),
    )
    check(claimVarianceMap(listOf(negative))["N"] == 0L, "negative clamped by default")
    check(
        claimVarianceMap(listOf(negative), includeNegativeVariance = true)["N"] == -10_000L,
        "negative preserved on request",
    )

    if (failures.isNotEmpty()) {
        failures.forEach { println("FAIL: $it") }
        kotlin.system.exitProcess(1)
    }
    println("OK: $checks claims checks passed")
}
