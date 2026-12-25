package com.keystone.health.core.data.pamedicaid

import com.keystone.health.core.domain.HearingForum
import com.keystone.health.core.domain.PlanType
import com.keystone.health.core.domain.Region

/**
 * Filing windows for a plan grievance and the following fair-hearing request.
 * Null means "not yet sourced"; it is never treated as zero.
 */
data class GrievanceTimelineRule(
    val id: String,
    val planType: PlanType = PlanType.UNKNOWN,
    val grievanceFilingWindowDays: Int? = null,
    val hearingRequestWindowDays: Int? = null,
    val hearingForum: HearingForum = HearingForum.UNKNOWN,
    val provenance: RuleProvenance,
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(grievanceFilingWindowDays == null || grievanceFilingWindowDays > 0) {
            "grievanceFilingWindowDays must be positive when present"
        }
        require(hearingRequestWindowDays == null || hearingRequestWindowDays > 0) {
            "hearingRequestWindowDays must be positive when present"
        }
    }
}

data class CountyRegionRule(
    val countyFips: String,
    val countyName: String,
    val defaultRegion: Region,
    val alternateRegion: Region? = null,
    val provenance: RuleProvenance,
) {
    init {
        require(COUNTY_FIPS.matches(countyFips)) { "countyFips must be 5 digits" }
        require(countyFips.startsWith("42")) { "PA county FIPS must start with 42" }
        require(countyName.isNotBlank()) { "countyName must not be blank" }
        require(defaultRegion != Region.UNSPECIFIED) { "defaultRegion must be resolved" }
        require(alternateRegion != Region.UNSPECIFIED) {
            "alternateRegion must be null or resolved"
        }
        require(alternateRegion == null || alternateRegion != defaultRegion) {
            "alternateRegion must differ from defaultRegion"
        }
    }

    private companion object {
        val COUNTY_FIPS = Regex("\\d{5}")
    }
}

data class DhsOfficeRecord(
    val id: String,
    val name: String,
    val region: Region,
    val phone: String? = null,
    val address: String? = null,
    val provenance: RuleProvenance,
) {
    init {
        require(id.isNotBlank()) { "id must not be blank" }
        require(name.isNotBlank()) { "name must not be blank" }
        require(region != Region.UNSPECIFIED) { "region must be resolved" }
        require(phone == null || phone.isNotBlank()) {
            "phone must be null or non-blank"
        }
        require(address == null || address.isNotBlank()) {
            "address must be null or non-blank"
        }
    }
}
