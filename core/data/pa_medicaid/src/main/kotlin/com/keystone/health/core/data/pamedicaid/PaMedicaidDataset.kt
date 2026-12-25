package com.keystone.health.core.data.pamedicaid

import com.keystone.health.core.domain.Region
import java.time.LocalDate

/** Raised when a [PaMedicaidDataset] fails integrity checks. */
class PaMedicaidValidationException(
    val errors: List<String>,
) : IllegalArgumentException(
    "PA Medicaid dataset is invalid: " + errors.joinToString("; "),
)

/**
 * One versioned PA Medicaid ruleset.
 *
 * Construction stays permissive so tests and partial drafts can exist, but a
 * repository must call [requireValid] before serving it.
 */
data class PaMedicaidDataset(
    val schemaVersion: Int,
    val generatedDate: LocalDate,
    val timelineRules: List<GrievanceTimelineRule> = emptyList(),
    val countyRules: List<CountyRegionRule> = emptyList(),
    val dhsOffices: List<DhsOfficeRecord> = emptyList(),
) {
    /**
     * Region precedence: an explicit, resolved region wins; otherwise the
     * county rule; otherwise [Region.UNSPECIFIED]. Never guess.
     */
    fun resolveRegion(explicitRegion: Region?, countyFips: String?): Region {
        if (explicitRegion != null && explicitRegion != Region.UNSPECIFIED) {
            return explicitRegion
        }
        if (countyFips != null) {
            countyRules.firstOrNull { it.countyFips == countyFips }?.let { rule ->
                return rule.defaultRegion
            }
        }
        return Region.UNSPECIFIED
    }

    /** Every region a county may belong to (two for straddling counties). */
    fun regionsForCounty(countyFips: String): List<Region> {
        val rule = countyRules.firstOrNull { it.countyFips == countyFips }
            ?: return emptyList()
        return listOfNotNull(rule.defaultRegion, rule.alternateRegion).distinct()
    }

    fun validationErrors(
        expectedCountyCount: Int = PA_COUNTY_COUNT,
    ): List<String> {
        val errors = mutableListOf<String>()
        if (schemaVersion < 1) {
            errors += "schemaVersion must be >= 1"
        }

        duplicateIds(timelineRules.map { it.id }, "timeline rule", errors)
        duplicateIds(dhsOffices.map { it.id }, "DHS office", errors)
        duplicateIds(countyRules.map { it.countyFips }, "county FIPS", errors)

        if (countyRules.size != expectedCountyCount) {
            errors += "expected $expectedCountyCount county rules, found ${countyRules.size}"
        }

        val fips = countyRules.map { it.countyFips }
        if (fips != fips.sorted()) {
            errors += "county rules must be sorted by FIPS"
        }
        val timelineIds = timelineRules.map { it.id }
        if (timelineIds != timelineIds.sorted()) {
            errors += "timeline rules must be sorted by id"
        }
        val officeIds = dhsOffices.map { it.id }
        if (officeIds != officeIds.sorted()) {
            errors += "DHS offices must be sorted by id"
        }
        return errors
    }

    fun requireValid(expectedCountyCount: Int = PA_COUNTY_COUNT) {
        val errors = validationErrors(expectedCountyCount)
        if (errors.isNotEmpty()) {
            throw PaMedicaidValidationException(errors)
        }
    }

    companion object {
        const val PA_COUNTY_COUNT = 67
    }
}

private fun duplicateIds(
    ids: List<String>,
    label: String,
    errors: MutableList<String>,
) {
    val duplicates = ids
        .groupingBy { it }
        .eachCount()
        .filterValues { it > 1 }
        .keys
        .sorted()
    if (duplicates.isNotEmpty()) {
        errors += "duplicate $label id(s): ${duplicates.joinToString()}"
    }
}
