package com.keystone.health.core.domain

/** Keystone service region. [UNSPECIFIED] must be resolved before display. */
enum class Region {
    EAST,
    WEST,
    UNSPECIFIED,
}

/** Benefit program behind a member's coverage. Never inferred from an ID prefix. */
enum class PlanType {
    MEDICAID_MANAGED_CARE,
    CHIP,
    COMMERCIAL,
    UNKNOWN,
}

/**
 * Member identity safe for UI state.
 *
 * Only masked identifiers belong here. Raw IDs must stay in a short-lived
 * input path and must never be logged or persisted in a header.
 */
data class Member(
    val internalId: String,
    val keystoneIdMasked: String,
    val medicaidIdMasked: String? = null,
    val planType: PlanType,
    val countyFips: String? = null,
    val region: Region = Region.UNSPECIFIED,
) {
    init {
        require(internalId.isNotBlank()) { "internalId must not be blank" }
        require(keystoneIdMasked.isNotBlank()) { "keystoneIdMasked must not be blank" }
        require(medicaidIdMasked == null || medicaidIdMasked.isNotBlank()) {
            "medicaidIdMasked must be null or non-blank"
        }
        require(countyFips == null || COUNTY_FIPS.matches(countyFips)) {
            "countyFips must be a 5-digit FIPS code"
        }
    }

    private companion object {
        val COUNTY_FIPS = Regex("\\d{5}")
    }
}
