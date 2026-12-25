package verify

import com.keystone.health.core.privacy.AmountBucketRule
import com.keystone.health.core.privacy.DeidentificationPolicy
import com.keystone.health.core.privacy.DeidentificationPolicyValidator
import com.keystone.health.core.privacy.ExportPreset
import com.keystone.health.core.privacy.FieldClassificationEntry
import com.keystone.health.core.privacy.PolicyViolationCode
import com.keystone.health.core.privacy.RedactionAction
import com.keystone.health.core.privacy.SensitivityTier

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

private fun validate(
    preset: ExportPreset = ExportPreset.DEIDENTIFIED_EXPORT,
    fields: List<FieldClassificationEntry> = emptyList(),
    cohorts: Map<String, Int> = emptyMap(),
) = DeidentificationPolicyValidator.validateExportRequest(
    preset = preset,
    policy = DeidentificationPolicy.defaultPolicy(),
    fields = fields,
    cohortSampleCounts = cohorts,
)

fun main() {
    // Presets: preview and the unsafe minimal preset can never export.
    check(!validate(preset = ExportPreset.STRICT_LOCAL_PREVIEW).isPublishable, "strict preview blocked")
    check(!validate(preset = ExportPreset.MINIMAL_UNSAFE).isPublishable, "minimal unsafe blocked")
    check(validate().isPublishable, "deidentified export with no fields passes")

    // Direct identifiers must be dropped, never tokenized in an export.
    val tokenizedDirect = FieldClassificationEntry(
        fieldName = "member_name",
        sensitivityTier = SensitivityTier.DIRECT_IDENTIFIER,
        selectedAction = RedactionAction.HMAC_TOKENIZE,
    )
    val directResult = validate(fields = listOf(tokenizedDirect))
    check(!directResult.isPublishable, "tokenized direct identifier blocked")
    check(
        directResult.violations.any { it.code == PolicyViolationCode.DIRECT_IDENTIFIER_NOT_DROPPED },
        "direct identifier violation code",
    )

    // Current default policy permits year-month dates (policy question, see v2 doc).
    val yearMonth = FieldClassificationEntry(
        fieldName = "service_date",
        sensitivityTier = SensitivityTier.QUASI_IDENTIFIER_TEMPORAL,
        selectedAction = RedactionAction.GENERALIZE_DATE_YEAR_MONTH,
    )
    check(validate(fields = listOf(yearMonth)).isPublishable, "default policy permits year-month")

    // Unstructured text needs explicit review confirmation.
    val notes = FieldClassificationEntry(
        fieldName = "appeal_notes",
        sensitivityTier = SensitivityTier.UNSTRUCTURED_HIGH_LEAKAGE,
        selectedAction = RedactionAction.EXCLUDE_UNLESS_EXPLICIT,
    )
    check(!validate(fields = listOf(notes)).isPublishable, "unreviewed notes blocked")
    check(
        validate(fields = listOf(notes.copy(explicitUserReviewConfirmed = true))).isPublishable,
        "reviewed notes pass",
    )

    // Small cohorts are reported (currently under a misnamed code).
    val smallCohort = validate(cohorts = mapOf("Lehigh|CO-50" to 3))
    check(!smallCohort.isPublishable, "small cohort blocked")
    check(
        smallCohort.violations.any {
            it.fieldName == "Lehigh|CO-50" &&
                it.code == PolicyViolationCode.COHORT_BELOW_THRESHOLD
        },
        "small cohort violation",
    )

    // Suppression boundary.
    check(
        DeidentificationPolicyValidator.evaluateCohortCell("k", 10, "10").suppressed,
        "n=10 suppressed",
    )
    check(
        !DeidentificationPolicyValidator.evaluateCohortCell("k", 11, "11").suppressed,
        "n=11 shown",
    )

    // Date generalization.
    check(
        DeidentificationPolicyValidator.generalizeIsoDate("2026-12-14") == "2026-12",
        "year-month",
    )
    check(
        DeidentificationPolicyValidator.generalizeIsoDate("2026-12-14", yearOnly = true) == "2026",
        "year only",
    )
    check(
        DeidentificationPolicyValidator.generalizeIsoDate("2026-13-01") == null,
        "invalid month",
    )
    check(DeidentificationPolicyValidator.generalizeIsoDate(null) == null, "null date")

    // Age top-coding.
    check(DeidentificationPolicyValidator.bucketAgeYears(89) == "80-89", "age 89 band")
    check(DeidentificationPolicyValidator.bucketAgeYears(90) == "90+", "age 90 top-coded")
    check(DeidentificationPolicyValidator.bucketAgeYears(null) == null, "null age")
    check(DeidentificationPolicyValidator.bucketAgeYears(-1) == null, "negative age")

    // Amount buckets.
    check(
        DeidentificationPolicyValidator.bucketAmountCents(-1) == "Negative / Credit Adjustment",
        "negative bucket",
    )
    check(DeidentificationPolicyValidator.bucketAmountCents(0) == "$0", "zero bucket")
    check(DeidentificationPolicyValidator.bucketAmountCents(9_999) == "$1-$99", "under $100")
    check(
        DeidentificationPolicyValidator.bucketAmountCents(10_000) == "$100-$499",
        "$100 boundary",
    )
    check(
        DeidentificationPolicyValidator.bucketAmountCents(Long.MAX_VALUE) == "$1,000+",
        "max bucket",
    )

    // Edge cases beyond the pasted JUnit suite.
    check(
        DeidentificationPolicyValidator.generalizeIsoDate("2026-01-99") == null,
        "invalid day should be rejected",
    )
    check(
        DeidentificationPolicyValidator.bucketAmountCents(Long.MIN_VALUE) ==
            "Negative / Credit Adjustment",
        "Long.MIN_VALUE maps to the negative bucket",
    )
    val overlappingBuckets = listOf(
        AmountBucketRule(0L, 100L, "first"),
        AmountBucketRule(50L, 200L, "second"),
    )
    check(
        DeidentificationPolicyValidator.bucketAmountCents(75L, overlappingBuckets) == "first",
        "raw bucket helper resolves overlapping rules by list order",
    )
    checkFails("inverted amount bucket rejected") {
        AmountBucketRule(minCentsInclusive = 200L, maxCentsInclusive = 100L, label = "inverted")
    }
    checkFails("overlapping policy buckets rejected") {
        DeidentificationPolicy(
            policyId = "overlap",
            allowedActionsByTier = emptyMap(),
            amountBuckets = overlappingBuckets,
        )
    }
    val weakPolicy = DeidentificationPolicy.defaultPolicy().copy(minimumCellCount = 10)
    check(
        DeidentificationPolicyValidator.validateExportRequest(
            preset = ExportPreset.DEIDENTIFIED_EXPORT,
            policy = weakPolicy,
            fields = emptyList(),
        ).violations.any { it.code == PolicyViolationCode.SMALL_CELL_THRESHOLD_TOO_LOW },
        "minimumCellCount below 11 is rejected",
    )
    val invalidTierAction = FieldClassificationEntry(
        fieldName = "county",
        sensitivityTier = SensitivityTier.QUASI_IDENTIFIER_COHORT,
        selectedAction = RedactionAction.HMAC_TOKENIZE,
    )
    check(
        !validate(fields = listOf(invalidTierAction)).isPublishable,
        "invalid cohort action is blocked",
    )

    if (failures.isNotEmpty()) {
        failures.forEach { println("FAIL: $it") }
        kotlin.system.exitProcess(1)
    }
    println("OK: $checks privacy checks passed")
}
