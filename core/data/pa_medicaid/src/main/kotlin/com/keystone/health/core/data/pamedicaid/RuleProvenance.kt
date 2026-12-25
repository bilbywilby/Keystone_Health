package com.keystone.health.core.data.pamedicaid

import java.time.LocalDate

/**
 * Source metadata for one regulatory fact.
 *
 * [verified] defaults to false so a draft can never masquerade as confirmed,
 * and a verified rule must name its source.
 */
data class RuleProvenance(
    val authority: String,
    val effectiveDate: LocalDate,
    val retrievedDate: LocalDate? = null,
    val sourceUrl: String? = null,
    val verified: Boolean = false,
    val notes: String? = null,
) {
    init {
        require(authority.isNotBlank()) { "authority must not be blank" }
        require(!verified || sourceUrl != null) { "verified rules require a sourceUrl" }
        require(retrievedDate == null || !retrievedDate.isBefore(effectiveDate)) {
            "retrievedDate cannot precede effectiveDate"
        }
    }
}
