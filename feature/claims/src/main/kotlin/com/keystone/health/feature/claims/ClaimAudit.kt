package com.keystone.health.feature.claims

import com.keystone.health.core.data.model.ClaimRecord
import com.keystone.health.core.data.model.ClaimStage
import kotlin.math.abs

data class EobBalanceSummary(
    val lineItemCount: Int,
    val totalBilledCents: Long,
    val totalAllowedCents: Long,
    val totalPlanPaidCents: Long,
    val totalPatientResponsibilityCents: Long,
    val totalWriteOffCents: Long,
    val unallocatedCents: Long,
    val headerVsLinesDeltaCents: Long?,
) {
    val allocatedCents: Long
        get() = totalPlanPaidCents + totalPatientResponsibilityCents

    val isReconciled: Boolean
        get() = lineItemCount > 0 && unallocatedCents == 0L
}

fun eobBalanceSummary(claim: ClaimRecord): EobBalanceSummary {
    val billed = claim.lineItems.sumOf { it.billedAmountCents }
    val lineAllowed = claim.lineItems.sumOf { it.allowedAmountCents }
    val planPaid = claim.lineItems.sumOf { it.payerPaidCents }
    val patient = claim.lineItems.sumOf { it.patientResponsibilityCents }
    val headerAllowed = claim.totalAllowedCents
    val effectiveAllowed = if (headerAllowed > 0L) headerAllowed else lineAllowed

    return EobBalanceSummary(
        lineItemCount = claim.lineItems.size,
        totalBilledCents = billed,
        totalAllowedCents = effectiveAllowed,
        totalPlanPaidCents = planPaid,
        totalPatientResponsibilityCents = patient,
        totalWriteOffCents = billed - effectiveAllowed,
        unallocatedCents = effectiveAllowed - (planPaid + patient),
        headerVsLinesDeltaCents = if (
            headerAllowed > 0L && claim.lineItems.isNotEmpty()
        ) {
            headerAllowed - lineAllowed
        } else {
            null
        },
    )
}

fun filterClaims(
    claims: List<ClaimRecord>,
    stageFilter: ClaimStage? = null,
    denialCodeFilter: String? = null,
    unresolvedOnly: Boolean = false,
    searchQuery: String = "",
): List<ClaimRecord> {
    if (claims.isEmpty()) return emptyList()
    val normalizedDenial = denialCodeFilter
        ?.trim()
        ?.uppercase()
        ?.takeIf { it.isNotEmpty() }
    val query = searchQuery.trim()

    return claims.filter { claim ->
        val matchesStage = stageFilter == null || claim.stage == stageFilter
        val matchesResolved = !unresolvedOnly || !claim.isResolved
        val matchesDenial = normalizedDenial == null ||
            claim.normalizedDenialCode == normalizedDenial
        val matchesQuery = query.isEmpty() || claim.matchesQuery(query)
        matchesStage && matchesResolved && matchesDenial && matchesQuery
    }
}

private fun ClaimRecord.matchesQuery(query: String): Boolean =
    id.contains(query, ignoreCase = true) ||
        title.contains(query, ignoreCase = true) ||
        carrierName.contains(query, ignoreCase = true) ||
        planType.contains(query, ignoreCase = true) ||
        paCounty.contains(query, ignoreCase = true) ||
        normalizedDenialCode?.contains(query, ignoreCase = true) == true ||
        lineItems.any { line ->
            line.cptCode.contains(query, ignoreCase = true) ||
                line.description.contains(query, ignoreCase = true)
        }

enum class ClaimCardTone {
    NEUTRAL,
    ACTIVE,
    ATTENTION,
    URGENT,
    RESOLVED,
}

data class ClaimCardStyle(
    val stage: ClaimStage,
    val stageLabel: String,
    val statusBadgeText: String,
    val tone: ClaimCardTone,
    val isElevated: Boolean,
)

fun claimCardStyle(claim: ClaimRecord): ClaimCardStyle {
    val denial = claim.normalizedDenialCode
    if (claim.isResolved) {
        return ClaimCardStyle(
            stage = claim.stage,
            stageLabel = "Resolved",
            statusBadgeText = if (denial != null) "Resolved · $denial" else "Resolved",
            tone = ClaimCardTone.RESOLVED,
            isElevated = false,
        )
    }
    return when (claim.stage) {
        ClaimStage.INTAKE -> ClaimCardStyle(
            stage = claim.stage,
            stageLabel = "Intake",
            statusBadgeText = if (denial != null) "Intake · $denial" else "Intake",
            tone = ClaimCardTone.NEUTRAL,
            isElevated = false,
        )
        ClaimStage.AUDIT_IN_PROGRESS -> ClaimCardStyle(
            stage = claim.stage,
            stageLabel = "Audit In Progress",
            statusBadgeText = if (denial != null) "Auditing · $denial" else "Auditing",
            tone = ClaimCardTone.ACTIVE,
            isElevated = true,
        )
        ClaimStage.PAID_OR_DENIED -> ClaimCardStyle(
            stage = claim.stage,
            stageLabel = "Paid or Denied",
            statusBadgeText = if (denial != null) "Denied · $denial" else "Paid / Adjudicated",
            tone = if (denial != null) ClaimCardTone.URGENT else ClaimCardTone.ACTIVE,
            isElevated = denial != null,
        )
        ClaimStage.APPEAL_FILED -> ClaimCardStyle(
            stage = claim.stage,
            stageLabel = "Appeal Filed",
            statusBadgeText = if (denial != null) "Appeal · $denial" else "Appeal Filed",
            tone = ClaimCardTone.ATTENTION,
            isElevated = true,
        )
        ClaimStage.RESOLVED -> ClaimCardStyle(
            stage = claim.stage,
            stageLabel = "Resolved",
            statusBadgeText = if (denial != null) "Resolved · $denial" else "Resolved",
            tone = ClaimCardTone.RESOLVED,
            isElevated = false,
        )
    }
}

enum class AppealReadinessTier {
    HIGH,
    MODERATE,
    LOW,
    NOT_APPLICABLE,
}

data class ClaimAppealReadiness(
    val claimId: String,
    val varianceCents: Long,
    val meetsMinimumVarianceThreshold: Boolean,
    val hasActionableDenialCode: Boolean,
    val readinessScore: Int,
    val tier: AppealReadinessTier,
    val isAppealRecommended: Boolean,
)

fun claimAppealReadiness(
    claim: ClaimRecord,
    minimumVarianceCents: Long = 2_500L,
    highReadinessVarianceCents: Long = 50_000L,
): ClaimAppealReadiness {
    val minimumVariance = minimumVarianceCents.coerceAtLeast(0L)
    val highVariance = highReadinessVarianceCents.coerceAtLeast(minimumVariance)
    val balance = eobBalanceSummary(claim)
    val variance = balance.totalBilledCents - balance.totalAllowedCents
    val positiveVariance = variance.coerceAtLeast(0L)
    val denial = claim.normalizedDenialCode
    val hasDenial = denial != null

    if (claim.isResolved) {
        return ClaimAppealReadiness(
            claimId = claim.id,
            varianceCents = variance,
            meetsMinimumVarianceThreshold = positiveVariance >= minimumVariance,
            hasActionableDenialCode = false,
            readinessScore = 0,
            tier = AppealReadinessTier.NOT_APPLICABLE,
            isAppealRecommended = false,
        )
    }

    val meetsThreshold = positiveVariance >= minimumVariance
    var score = 0
    if (meetsThreshold) score += 45
    if (hasDenial) score += 35
    if (claim.stage == ClaimStage.PAID_OR_DENIED || claim.stage == ClaimStage.APPEAL_FILED) {
        score += 10
    }
    if (positiveVariance >= highVariance) score += 10
    val boundedScore = score.coerceIn(0, 100)
    val tier = when {
        boundedScore >= 80 -> AppealReadinessTier.HIGH
        boundedScore >= 45 -> AppealReadinessTier.MODERATE
        else -> AppealReadinessTier.LOW
    }

    return ClaimAppealReadiness(
        claimId = claim.id,
        varianceCents = variance,
        meetsMinimumVarianceThreshold = meetsThreshold,
        hasActionableDenialCode = hasDenial,
        readinessScore = boundedScore,
        tier = tier,
        isAppealRecommended = meetsThreshold && hasDenial,
    )
}

/**
 * Variance lookup keyed by claim ID. Duplicate IDs keep the entry with the
 * largest magnitude, so a partial record cannot overwrite a larger variance.
 */
fun claimVarianceMap(
    claims: List<ClaimRecord>,
    includeNegativeVariance: Boolean = false,
): Map<String, Long> {
    if (claims.isEmpty()) return emptyMap()
    val result = LinkedHashMap<String, Long>(claims.size)
    for (claim in claims) {
        val readiness = claimAppealReadiness(claim)
        val variance = if (includeNegativeVariance) {
            readiness.varianceCents
        } else {
            readiness.varianceCents.coerceAtLeast(0L)
        }
        val existing = result[claim.id]
        if (existing == null || magnitude(variance) > magnitude(existing)) {
            result[claim.id] = variance
        }
    }
    return result
}

private fun magnitude(value: Long): Long =
    if (value == Long.MIN_VALUE) Long.MAX_VALUE else abs(value)
