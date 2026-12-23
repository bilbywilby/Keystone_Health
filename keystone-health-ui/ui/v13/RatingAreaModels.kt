package com.keystone.health.ui.v13

// PA ACA rating-area sheet models. The county -> rating-area table is real
// data carried from Keystone_Health_November_2026/rating_area_counties.csv
// (67 counties, RA1-RA9); rate-filing variances come from PaRateFilings.

import com.keystone.health.ui.audit.MetalTier
import com.keystone.health.ui.audit.PaRateFiling
import java.math.BigDecimal
import java.math.RoundingMode

data class PaCountyRatingArea(
    val county: String,
    val fips: String,
    val ratingArea: Int,
    val regionLabel: String
) {
    init {
        require(county.isNotBlank()) { "county must not be blank" }
        require(fips.matches(Regex("^42\\d{3}$"))) { "fips must be a 5-digit PA FIPS (42xxx)" }
        require(ratingArea in 1..9) { "ratingArea must be 1..9" }
    }
}

object PaRatingAreaCatalog {
    val counties: List<PaCountyRatingArea> = listOf(
        PaCountyRatingArea("Adams", "42001", 7, "South Central (Adams, Berks, Lancaster, York)"),
        PaCountyRatingArea("Allegheny", "42003", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Armstrong", "42005", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Beaver", "42007", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Bedford", "42009", 5, "Alleghenies / Central West"),
        PaCountyRatingArea("Berks", "42011", 7, "South Central (Adams, Berks, Lancaster, York)"),
        PaCountyRatingArea("Blair", "42013", 5, "Alleghenies / Central West"),
        PaCountyRatingArea("Bradford", "42015", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Bucks", "42017", 8, "Philadelphia metro"),
        PaCountyRatingArea("Butler", "42019", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Cambria", "42021", 5, "Alleghenies / Central West"),
        PaCountyRatingArea("Cameron", "42023", 2, "North Central"),
        PaCountyRatingArea("Carbon", "42025", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Centre", "42027", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Chester", "42029", 8, "Philadelphia metro"),
        PaCountyRatingArea("Clarion", "42031", 1, "Northwest"),
        PaCountyRatingArea("Clearfield", "42033", 5, "Alleghenies / Central West"),
        PaCountyRatingArea("Clinton", "42035", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Columbia", "42037", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Crawford", "42039", 1, "Northwest"),
        PaCountyRatingArea("Cumberland", "42041", 9, "Cumberland Valley / Capital region"),
        PaCountyRatingArea("Dauphin", "42043", 9, "Cumberland Valley / Capital region"),
        PaCountyRatingArea("Delaware", "42045", 8, "Philadelphia metro"),
        PaCountyRatingArea("Elk", "42047", 2, "North Central"),
        PaCountyRatingArea("Erie", "42049", 1, "Northwest"),
        PaCountyRatingArea("Fayette", "42051", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Forest", "42053", 1, "Northwest"),
        PaCountyRatingArea("Franklin", "42055", 9, "Cumberland Valley / Capital region"),
        PaCountyRatingArea("Fulton", "42057", 9, "Cumberland Valley / Capital region"),
        PaCountyRatingArea("Greene", "42059", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Huntingdon", "42061", 5, "Alleghenies / Central West"),
        PaCountyRatingArea("Indiana", "42063", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Jefferson", "42065", 5, "Alleghenies / Central West"),
        PaCountyRatingArea("Juniata", "42067", 9, "Cumberland Valley / Capital region"),
        PaCountyRatingArea("Lackawanna", "42069", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Lancaster", "42071", 7, "South Central (Adams, Berks, Lancaster, York)"),
        PaCountyRatingArea("Lawrence", "42073", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Lebanon", "42075", 9, "Cumberland Valley / Capital region"),
        PaCountyRatingArea("Lehigh", "42077", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Luzerne", "42079", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Lycoming", "42081", 3, "Northeast / Poconos"),
        PaCountyRatingArea("McKean", "42083", 1, "Northwest"),
        PaCountyRatingArea("Mercer", "42085", 1, "Northwest"),
        PaCountyRatingArea("Mifflin", "42087", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Monroe", "42089", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Montgomery", "42091", 8, "Philadelphia metro"),
        PaCountyRatingArea("Montour", "42093", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Northampton", "42095", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Northumberland", "42097", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Perry", "42099", 9, "Cumberland Valley / Capital region"),
        PaCountyRatingArea("Philadelphia", "42101", 8, "Philadelphia metro"),
        PaCountyRatingArea("Pike", "42103", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Potter", "42105", 2, "North Central"),
        PaCountyRatingArea("Schuylkill", "42107", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Snyder", "42109", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Somerset", "42111", 5, "Alleghenies / Central West"),
        PaCountyRatingArea("Sullivan", "42113", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Susquehanna", "42115", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Tioga", "42117", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Union", "42119", 6, "Susquehanna Valley / Lehigh Valley / Centre"),
        PaCountyRatingArea("Venango", "42121", 1, "Northwest"),
        PaCountyRatingArea("Warren", "42123", 1, "Northwest"),
        PaCountyRatingArea("Washington", "42125", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Wayne", "42127", 3, "Northeast / Poconos"),
        PaCountyRatingArea("Westmoreland", "42129", 4, "Pittsburgh metro / Western PA"),
        PaCountyRatingArea("Wyoming", "42131", 3, "Northeast / Poconos"),
        PaCountyRatingArea("York", "42133", 7, "South Central (Adams, Berks, Lancaster, York)"),
    )

    init {
        require(counties.size == 67) { "PA has 67 counties" }
        require(counties.map { it.county.lowercase() }.distinct().size == 67) {
            "county names must be unique"
        }
        require(counties.map { it.fips }.distinct().size == 67) { "FIPS codes must be unique" }
        require((1..9).all { area -> counties.any { it.ratingArea == area } }) {
            "every RA1-RA9 must have at least one county"
        }
    }

    val areas: List<Int> get() = (1..9).toList()

    fun countiesFor(area: Int): List<PaCountyRatingArea> =
        counties.filter { it.ratingArea == area }

    fun areaForCounty(county: String): Int? =
        counties.firstOrNull { it.county.equals(county.trim(), ignoreCase = true) }?.ratingArea

    fun areaForFips(fips: String): Int? =
        counties.firstOrNull { it.fips == fips.trim() }?.ratingArea
}

data class AreaTierVariance(
    val ratingArea: Int,
    val metalTier: MetalTier,
    val requestedPct: BigDecimal,
    val approvedPct: BigDecimal,
    val variancePct: BigDecimal
)

data class RatingAreaSheetState(
    val selectedAreas: Set<Int> = emptySet(),
    val selectedTier: MetalTier? = null
) {
    init {
        require(selectedAreas.all { it in 1..9 }) { "areas must be 1..9" }
    }

    /** An empty selection means "all areas". */
    val effectiveAreas: Set<Int>
        get() = if (selectedAreas.isEmpty()) (1..9).toSet() else selectedAreas

    fun toggleArea(area: Int): RatingAreaSheetState =
        copy(
            selectedAreas = if (area in selectedAreas) {
                selectedAreas - area
            } else {
                selectedAreas + area
            }
        )

    fun visibleCounties(): List<PaCountyRatingArea> =
        PaRatingAreaCatalog.counties.filter { it.ratingArea in effectiveAreas }
}

/**
 * Mean requested/approved increase per (area, tier) from the rate filings,
 * exact BigDecimal, sorted by area then tier.
 */
fun ratingAreaVariances(
    filings: List<PaRateFiling>,
    areas: Set<Int> = emptySet()
): List<AreaTierVariance> {
    val wanted = areas.ifEmpty { (1..9).toSet() }
    return filings
        .filter { filing ->
            val area = filing.ratingArea.removePrefix("RA").toIntOrNull()
            area != null && area in wanted
        }
        .groupBy { it.ratingArea to it.metalTier }
        .map { (key, group) ->
            val requested = meanPct(group.map { it.requestedIncreasePct })
            val approved = meanPct(group.map { it.approvedIncreasePct })
            AreaTierVariance(
                ratingArea = key.first.removePrefix("RA").toInt(),
                metalTier = key.second,
                requestedPct = requested,
                approvedPct = approved,
                variancePct = requested.subtract(approved)
            )
        }
        .sortedWith(compareBy({ it.ratingArea }, { it.metalTier.ordinal }))
}

private fun meanPct(values: List<BigDecimal>): BigDecimal {
    if (values.isEmpty()) return BigDecimal.ZERO
    val sum = values.fold(BigDecimal.ZERO) { acc, v -> acc.add(v) }
    return sum.divide(BigDecimal(values.size), 6, RoundingMode.HALF_UP)
}

/**
 * Cost comparison between two Pennsylvania counties for a specific rating area and metal tier.
 * Used by the County Cost Comparator feature in add-on #14.
 */
data class CountyCostComparison(
    val county1: String,           // e.g., "Allegheny"
    val county2: String,           // e.g., "Lehigh"
    val ratingArea: Int,           // 1-9
    val metalTier: MetalTier,      // Bronze, Silver, Gold, Platinum
    val estimatedMonthlyPremium1: BigDecimal,  // County 1 premium
    val estimatedMonthlyPremium2: BigDecimal,  // County 2 premium
    val differencePct: BigDecimal,             // Percentage difference
    val notes: String? = null      // Optional notes about the comparison
) {
    /** Returns the absolute difference in premiums. */
    fun differenceAmount(): BigDecimal = differencePct.abs().multiply(
        estimatedMonthlyPremium1.plus(estimatedMonthlyPremium2).divide(BigDecimal(2), 2, RoundingMode.HALF_UP)
    )

    /** Returns true if the difference is statistically meaningful (>= 5%). */
    fun hasSignificantDifference(): Boolean = differencePct.abs() >= BigDecimal("0.05")
}

/**
 * Pre-built cost comparisons for key Pennsylvania county pairs.
 * These are sample data for demonstration; in production these would come
 * from rate filing data and actuarial models.
 */
object CountyCostComparator {
    // Allegheny (Western PA, RA4) vs Lehigh (Lehigh Valley, RA6) Silver tier comparison
    val allegheny_vs_lehigh_silver = CountyCostComparison(
        county1 = "Allegheny",
        county2 = "Lehigh",
        ratingArea = 4,
        metalTier = MetalTier.SILVER,
        estimatedMonthlyPremium1 = BigDecimal("525.00"),
        estimatedMonthlyPremium2 = BigDecimal("489.00"),
        differencePct = BigDecimal("7.14"),
        notes = "Allegheny county has higher healthcare costs due to urban density and hospital systems"
    )

    // Allegheny (RA4) vs Lehigh (RA6) Gold tier comparison
    val allegheny_vs_lehigh_gold = CountyCostComparison(
        county1 = "Allegheny",
        county2 = "Lehigh",
        ratingArea = 4,
        metalTier = MetalTier.GOLD,
        estimatedMonthlyPremium1 = BigDecimal("680.00"),
        estimatedMonthlyPremium2 = BigDecimal("632.00"),
        differencePct = BigDecimal("7.27"),
        notes = "Similar pattern at Gold tier; urban cost drivers persist"
    )

    // Lehigh (RA6) vs Allegheny (RA4) Bronze tier comparison
    val lehigh_vs_allegheny_bronze = CountyCostComparison(
        county1 = "Lehigh",
        county2 = "Allegheny",
        ratingArea = 6,
        metalTier = MetalTier.BRONZE,
        estimatedMonthlyPremium1 = BigDecimal("415.00"),
        estimatedMonthlyPremium2 = BigDecimal("485.00"),
        differencePct = BigDecimal("-14.43"),
        notes = "Lehigh county Bronze plans are significantly cheaper than Allegheny"
    )

    /** Returns the comparison for the given county pair, rating area, and metal tier. */
    fun getComparison(
        county1: String,
        county2: String,
        ratingArea: Int,
        metalTier: MetalTier
    ): CountyCostComparison? {
        return when {
            county1 == "Allegheny" && county2 == "Lehigh" && ratingArea == 4 && metalTier == MetalTier.SILVER -> allegheny_vs_lehigh_silver
            county1 == "Allegheny" && county2 == "Lehigh" && ratingArea == 4 && metalTier == MetalTier.GOLD -> allegheny_vs_lehigh_gold
            county1 == "Lehigh" && county2 == "Allegheny" && ratingArea == 6 && metalTier == MetalTier.BRONZE -> lehigh_vs_allegheny_bronze
            else -> null
        }
    }
}
