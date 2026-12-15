package com.keystone.health.core.privacy

import java.time.LocalDate
import java.time.YearMonth
import java.time.format.DateTimeParseException

object DeidentificationPolicyValidator {

    fun validateExportRequest(
        preset: ExportPreset,
        policy: DeidentificationPolicy,
        fields: List<FieldClassificationEntry>,
        cohortSampleCounts: Map<String, Int> = emptyMap(),
    ): PolicyValidationResult {
        val violations = mutableListOf<PolicyViolation>()
        val residualQuasi = mutableListOf<String>()

        if (!preset.allowExport || preset == ExportPreset.MINIMAL_UNSAFE) {
            violations += PolicyViolation(
                code = if (preset == ExportPreset.MINIMAL_UNSAFE) {
                    PolicyViolationCode.MINIMAL_PRESET_NOT_PUBLISHABLE
                } else {
                    PolicyViolationCode.PRESET_NOT_PUBLISHABLE
                },
                fieldName = null,
                message = "Preset ${preset.name} is not permitted for export or publishing.",
            )
        }

        if (policy.minimumCellCount < 11) {
            violations += PolicyViolation(
                code = PolicyViolationCode.SMALL_CELL_THRESHOLD_TOO_LOW,
                fieldName = null,
                message = "Minimum cell count must be at least 11 (configured=${policy.minimumCellCount}).",
            )
        }

        for (entry in fields) {
            val allowedActions = policy.allowedActionsByTier[entry.sensitivityTier].orEmpty()
            if (entry.selectedAction !in allowedActions) {
                val violationCode = when (entry.sensitivityTier) {
                    SensitivityTier.DIRECT_IDENTIFIER -> PolicyViolationCode.DIRECT_IDENTIFIER_NOT_DROPPED
                    SensitivityTier.PSEUDONYMIZABLE_IDENTIFIER -> PolicyViolationCode.RAW_PSEUDONYMIZABLE_ID_ALLOWED
                    SensitivityTier.QUASI_IDENTIFIER_TEMPORAL -> PolicyViolationCode.EXACT_DATE_OR_UNTOP_CODED_AGE_ALLOWED
                    SensitivityTier.QUASI_IDENTIFIER_FINANCIAL -> PolicyViolationCode.EXACT_AMOUNT_CENTS_ALLOWED
                    SensitivityTier.UNSTRUCTURED_HIGH_LEAKAGE -> PolicyViolationCode.UNSTRUCTURED_TEXT_INCLUDED_WITHOUT_EXPLICIT_REVIEW
                    SensitivityTier.AGGREGATE_METRIC -> PolicyViolationCode.AGGREGATE_MISSING_SAMPLE_COUNT_OR_SUPPRESSION
                    else -> PolicyViolationCode.MINIMAL_PRESET_NOT_PUBLISHABLE
                }
                violations += PolicyViolation(
                    code = violationCode,
                    fieldName = entry.fieldName,
                    message = "Action ${entry.selectedAction} is not allowed for ${entry.sensitivityTier} on field '${entry.fieldName}'.",
                )
            }

            if (entry.sensitivityTier == SensitivityTier.UNSTRUCTURED_HIGH_LEAKAGE &&
                entry.selectedAction == RedactionAction.EXCLUDE_UNLESS_EXPLICIT &&
                !entry.explicitUserReviewConfirmed
            ) {
                violations += PolicyViolation(
                    code = PolicyViolationCode.UNSTRUCTURED_TEXT_INCLUDED_WITHOUT_EXPLICIT_REVIEW,
                    fieldName = entry.fieldName,
                    message = "Unstructured field '${entry.fieldName}' requires explicit review confirmation before export.",
                )
            }

            if (entry.selectedAction != RedactionAction.DROP &&
                entry.sensitivityTier != SensitivityTier.DIRECT_IDENTIFIER
            ) {
                residualQuasi += "${entry.fieldName} (${entry.selectedAction.name})"
            }
        }

        for ((cohortKey, count) in cohortSampleCounts) {
            if (count < policy.minimumCellCount) {
                violations += PolicyViolation(
                    code = PolicyViolationCode.COHORT_BELOW_THRESHOLD,
                    fieldName = cohortKey,
                    message = "Cohort '$cohortKey' has sample count $count below threshold ${policy.minimumCellCount}.",
                )
            }
        }

        return PolicyValidationResult(
            isPublishable = violations.isEmpty(),
            violations = violations,
            residualQuasiIdentifiers = residualQuasi.distinct(),
        )
    }

    fun evaluateCohortCell(
        cohortKey: String,
        sampleCount: Int,
        valueLabel: String,
        minimumCellCount: Int = 11,
        suppressionPlaceholder: String = "SUPPRESSED (n < $minimumCellCount)",
    ): CohortCellEvaluation = if (sampleCount < minimumCellCount) {
        CohortCellEvaluation(
            cohortKey = cohortKey,
            sampleCount = sampleCount,
            suppressed = true,
            displayValue = suppressionPlaceholder,
        )
    } else {
        CohortCellEvaluation(
            cohortKey = cohortKey,
            sampleCount = sampleCount,
            suppressed = false,
            displayValue = valueLabel,
        )
    }

    /**
     * Generalizes an ISO date string (YYYY-MM-DD) to YYYY-MM or YYYY.
     * Returns null if input is blank or malformed.
     */
    fun generalizeIsoDate(
        isoDate: String?,
        yearOnly: Boolean = false,
    ): String? {
        val trimmed = isoDate?.trim().orEmpty()
        if (trimmed.isEmpty()) return null
        val parsed = try {
            LocalDate.parse(trimmed)
        } catch (_: DateTimeParseException) {
            return null
        }
        return if (yearOnly) parsed.year.toString() else YearMonth.from(parsed).toString()
    }

    /**
     * Top-codes ages above [topCodeAgeAbove] (default 89 per HIPAA Safe Harbor style).
     */
    fun bucketAgeYears(
        ageYears: Int?,
        topCodeAgeAbove: Int = 89,
    ): String? {
        if (ageYears == null || ageYears < 0) return null
        return if (ageYears > topCodeAgeAbove) {
            "${topCodeAgeAbove + 1}+"
        } else {
            val lower = (ageYears / 10) * 10
            val upper = lower + 9
            "$lower-$upper"
        }
    }

    /**
     * Maps exact Long cents to a configured policy bucket label.
     */
    fun bucketAmountCents(
        amountCents: Long,
        buckets: List<AmountBucketRule> = DeidentificationPolicy.defaultAmountBuckets(),
    ): String {
        val matched = buckets.firstOrNull { rule ->
            val aboveMin = amountCents >= rule.minCentsInclusive
            val belowMax = rule.maxCentsInclusive == null || amountCents <= rule.maxCentsInclusive
            aboveMin && belowMax
        }
        return matched?.label ?: "UNBUCKETED"
    }
}
