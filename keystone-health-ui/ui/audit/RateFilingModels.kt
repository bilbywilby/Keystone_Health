package com.keystone.health.ui.audit

// PA rate-filing placeholder models for the Rate Explorer. Pure Kotlin/JDK:
// exact percentages with BigDecimal, strict ISO dates, and explicit source
// metadata (label + last-updated) so nothing looks like live data by accident.

import java.math.BigDecimal
import java.math.RoundingMode
import java.time.LocalDate
import java.time.format.DateTimeParseException

enum class MetalTier(val label: String) {
    CATASTROPHIC("Catastrophic"),
    BRONZE("Bronze"),
    SILVER("Silver"),
    GOLD("Gold"),
    PLATINUM("Platinum")
}

private fun validIsoDate(value: String): Boolean =
    value.length == 10 && try {
        LocalDate.parse(value)
        true
    } catch (e: DateTimeParseException) {
        false
    }

data class PaRateFiling(
    val filingId: String,
    val carrierName: String,
    val ratingArea: String,
    val metalTier: MetalTier,
    val planYear: Int,
    val requestedIncreasePct: BigDecimal,
    val approvedIncreasePct: BigDecimal,
    val effectiveDateIso: String,
    val sourceLabel: String,
    val lastUpdatedIso: String
) {
    init {
        require(filingId.isNotBlank()) { "filingId must not be blank" }
        require(carrierName.isNotBlank()) { "carrierName must not be blank" }
        require(ratingArea.matches(Regex("^RA[1-9]$"))) { "ratingArea must be RA1..RA9" }
        require(planYear in 2014..2100) { "planYear out of range" }
        require(requestedIncreasePct >= BigDecimal.ZERO) { "requested increase must be non-negative" }
        require(approvedIncreasePct >= BigDecimal.ZERO) { "approved increase must be non-negative" }
        require(approvedIncreasePct <= requestedIncreasePct) {
            "approved (${approvedIncreasePct}) cannot exceed requested (${requestedIncreasePct})"
        }
        require(validIsoDate(effectiveDateIso)) { "effectiveDateIso must be yyyy-MM-dd" }
        require(validIsoDate(lastUpdatedIso)) { "lastUpdatedIso must be yyyy-MM-dd" }
        require(sourceLabel.isNotBlank()) { "sourceLabel must not be blank" }
    }
}

object PaRateFilings {

    const val SOURCE_LABEL: String = "PA Insurance Department filing placeholder (synthetic)"

    /** Synthetic filings for previews. Public aggregate percentages inspired the ranges; no real data. */
    val samples: List<PaRateFiling> = listOf(
        filing("RF-2027-001", "Highmark Blue Cross Blue Shield", "RA1", MetalTier.SILVER, "17.14", "15.97", "2027-01-01"),
        filing("RF-2027-002", "Independence Blue Cross", "RA2", MetalTier.SILVER, "16.80", "15.97", "2027-01-01"),
        filing("RF-2027-003", "UPMC Health Plan", "RA7", MetalTier.GOLD, "12.40", "11.10", "2027-01-01"),
        filing("RF-2027-004", "Geisinger Health Plan", "RA5", MetalTier.BRONZE, "9.75", "8.40", "2027-01-01"),
        filing("RF-2027-005", "Capital Blue Cross", "RA3", MetalTier.SILVER, "21.50", "19.20", "2027-01-01"),
        filing("RF-2027-006", "AmeriHealth", "RA8", MetalTier.GOLD, "14.05", "13.30", "2027-01-01"),
        filing("RF-2027-007", "Aetna", "RA1", MetalTier.BRONZE, "7.20", "6.10", "2027-01-01"),
        filing("RF-2027-008", "UPMC Health Plan", "RA9", MetalTier.SILVER, "18.60", "17.05", "2027-01-01")
    )

    private fun filing(
        id: String,
        carrier: String,
        area: String,
        tier: MetalTier,
        requested: String,
        approved: String,
        effective: String
    ): PaRateFiling = PaRateFiling(
        filingId = id,
        carrierName = carrier,
        ratingArea = area,
        metalTier = tier,
        planYear = 2027,
        requestedIncreasePct = BigDecimal(requested).setScale(2, RoundingMode.HALF_UP),
        approvedIncreasePct = BigDecimal(approved).setScale(2, RoundingMode.HALF_UP),
        effectiveDateIso = effective,
        sourceLabel = SOURCE_LABEL,
        lastUpdatedIso = "2026-12-21"
    )

    fun forRatingAreas(filings: List<PaRateFiling>, areas: Collection<String>): List<PaRateFiling> =
        filings
            .filter { it.ratingArea in areas }
            .sortedWith(compareBy({ it.ratingArea }, { it.carrierName }, { it.metalTier.ordinal }))

    fun averageApprovedPct(filings: List<PaRateFiling>): BigDecimal {
        if (filings.isEmpty()) return BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP)
        val total = filings.fold(BigDecimal.ZERO) { acc, item -> acc + item.approvedIncreasePct }
        return total.divide(BigDecimal(filings.size), 2, RoundingMode.HALF_UP)
    }
}
