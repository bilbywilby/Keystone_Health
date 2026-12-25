package com.keystone.health.core.privacy

enum class SensitivityTier {
    DIRECT_IDENTIFIER,
    QUASI_IDENTIFIER_TEMPORAL,
    PSEUDONYMIZABLE_IDENTIFIER,
    QUASI_IDENTIFIER_INSTITUTIONAL,
    QUASI_IDENTIFIER_COHORT,
    QUASI_IDENTIFIER_FINANCIAL,
    UNSTRUCTURED_HIGH_LEAKAGE,
    AGGREGATE_METRIC,
}

enum class RedactionAction {
    DROP,
    HMAC_TOKENIZE,
    GENERALIZE_DATE_YEAR_MONTH,
    GENERALIZE_DATE_YEAR_ONLY,
    GENERALIZE_AGE_BAND_CAP_89,
    BUCKET_AMOUNT_CENTS,
    SUPPRESS_SMALL_CELL,
    EXCLUDE_UNLESS_EXPLICIT,
}

enum class ExportPreset(val allowExport: Boolean) {
    STRICT_LOCAL_PREVIEW(allowExport = false),
    MINIMAL_UNSAFE(allowExport = false),
    DEIDENTIFIED_EXPORT(allowExport = true),
    RESEARCH_AGGREGATE(allowExport = true),
}

enum class PolicyViolationCode {
    MINIMAL_PRESET_NOT_PUBLISHABLE,
    PRESET_NOT_PUBLISHABLE,
    DIRECT_IDENTIFIER_NOT_DROPPED,
    RAW_PSEUDONYMIZABLE_ID_ALLOWED,
    EXACT_DATE_OR_UNTOP_CODED_AGE_ALLOWED,
    EXACT_AMOUNT_CENTS_ALLOWED,
    SMALL_CELL_THRESHOLD_TOO_LOW,
    COHORT_BELOW_THRESHOLD,
    UNSTRUCTURED_TEXT_INCLUDED_WITHOUT_EXPLICIT_REVIEW,
    AGGREGATE_MISSING_SAMPLE_COUNT_OR_SUPPRESSION,
}

data class PolicyViolation(
    val code: PolicyViolationCode,
    val fieldName: String?,
    val message: String,
)

data class AmountBucketRule(
    val minCentsInclusive: Long,
    val maxCentsInclusive: Long?,
    val label: String,
) {
    init {
        require(label.isNotBlank()) { "label must not be blank" }
        require(maxCentsInclusive == null || minCentsInclusive <= maxCentsInclusive) {
            "minCentsInclusive must be <= maxCentsInclusive"
        }
    }
}

data class DeidentificationPolicy(
    val policyId: String,
    val minimumCellCount: Int = 11,
    val topCodeAgeAbove: Int = 89,
    val allowedActionsByTier: Map<SensitivityTier, Set<RedactionAction>>,
    val amountBuckets: List<AmountBucketRule> = defaultAmountBuckets(),
) {
    init {
        require(policyId.isNotBlank()) { "policyId must not be blank" }
        require(minimumCellCount >= 1) { "minimumCellCount must be >= 1" }
        require(topCodeAgeAbove >= 0) { "topCodeAgeAbove must be >= 0" }
        require(amountBuckets.isNotEmpty()) { "amountBuckets must not be empty" }
        val sorted = amountBuckets.sortedBy { it.minCentsInclusive }
        require(sorted == amountBuckets) {
            "amountBuckets must be sorted by minCentsInclusive"
        }
        sorted.zipWithNext().forEach { (lower, upper) ->
            val lowerMax = lower.maxCentsInclusive ?: Long.MAX_VALUE
            require(lowerMax < upper.minCentsInclusive) {
                "amount buckets overlap: '${lower.label}' and '${upper.label}'"
            }
        }
    }

    companion object {
        fun defaultAmountBuckets(): List<AmountBucketRule> = listOf(
            AmountBucketRule(
                minCentsInclusive = Long.MIN_VALUE,
                maxCentsInclusive = -1L,
                label = "Negative / Credit Adjustment",
            ),
            AmountBucketRule(
                minCentsInclusive = 0L,
                maxCentsInclusive = 0L,
                label = "$0",
            ),
            AmountBucketRule(
                minCentsInclusive = 1L,
                maxCentsInclusive = 9_999L,
                label = "$1-$99",
            ),
            AmountBucketRule(
                minCentsInclusive = 10_000L,
                maxCentsInclusive = 49_999L,
                label = "$100-$499",
            ),
            AmountBucketRule(
                minCentsInclusive = 50_000L,
                maxCentsInclusive = 99_999L,
                label = "$500-$999",
            ),
            AmountBucketRule(
                minCentsInclusive = 100_000L,
                maxCentsInclusive = Long.MAX_VALUE,
                label = "$1,000+",
            ),
        )

        fun defaultPolicy(): DeidentificationPolicy = DeidentificationPolicy(
            policyId = "keystone-local-deid-v1",
            minimumCellCount = 11,
            topCodeAgeAbove = 89,
            allowedActionsByTier = mapOf(
                SensitivityTier.DIRECT_IDENTIFIER to setOf(RedactionAction.DROP),
                SensitivityTier.QUASI_IDENTIFIER_TEMPORAL to setOf(
                    RedactionAction.DROP,
                    RedactionAction.GENERALIZE_DATE_YEAR_MONTH,
                    RedactionAction.GENERALIZE_DATE_YEAR_ONLY,
                    RedactionAction.GENERALIZE_AGE_BAND_CAP_89,
                ),
                SensitivityTier.PSEUDONYMIZABLE_IDENTIFIER to setOf(
                    RedactionAction.DROP,
                    RedactionAction.HMAC_TOKENIZE,
                ),
                SensitivityTier.QUASI_IDENTIFIER_INSTITUTIONAL to setOf(
                    RedactionAction.DROP,
                    RedactionAction.SUPPRESS_SMALL_CELL,
                ),
                SensitivityTier.QUASI_IDENTIFIER_COHORT to setOf(
                    RedactionAction.DROP,
                    RedactionAction.SUPPRESS_SMALL_CELL,
                ),
                SensitivityTier.QUASI_IDENTIFIER_FINANCIAL to setOf(
                    RedactionAction.DROP,
                    RedactionAction.BUCKET_AMOUNT_CENTS,
                ),
                SensitivityTier.UNSTRUCTURED_HIGH_LEAKAGE to setOf(
                    RedactionAction.DROP,
                    RedactionAction.EXCLUDE_UNLESS_EXPLICIT,
                ),
                SensitivityTier.AGGREGATE_METRIC to setOf(
                    RedactionAction.SUPPRESS_SMALL_CELL,
                ),
            ),
        )
    }
}

data class FieldClassificationEntry(
    val fieldName: String,
    val sensitivityTier: SensitivityTier,
    val selectedAction: RedactionAction,
    val explicitUserReviewConfirmed: Boolean = false,
)

data class CohortCellEvaluation(
    val cohortKey: String,
    val sampleCount: Int,
    val suppressed: Boolean,
    val displayValue: String?,
)

data class PolicyValidationResult(
    val isPublishable: Boolean,
    val violations: List<PolicyViolation>,
    val residualQuasiIdentifiers: List<String>,
)
