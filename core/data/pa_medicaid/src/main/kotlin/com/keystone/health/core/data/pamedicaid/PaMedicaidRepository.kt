package com.keystone.health.core.data.pamedicaid

import com.keystone.health.core.domain.PlanType
import com.keystone.health.core.domain.Region

/** Read-only, local source of PA Medicaid rules. No network calls. */
interface PaMedicaidRepository {
    fun timelineRules(planType: PlanType? = null): List<GrievanceTimelineRule>

    fun countyRule(countyFips: String): CountyRegionRule?

    fun countyRules(): List<CountyRegionRule>

    fun dhsOffices(region: Region? = null): List<DhsOfficeRecord>
}
