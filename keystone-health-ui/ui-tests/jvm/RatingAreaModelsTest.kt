package com.keystone.health.ui.v13

// JVM unit tests for the rating-area sheet models (real 67-county table,
// exact-decimal rate-filing variances, chip selection state).

import com.keystone.health.ui.audit.MetalTier
import com.keystone.health.ui.audit.PaRateFilings
import java.math.BigDecimal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RatingAreaModelsTest {

    @Test
    fun catalogHasAll67CountiesOnce() {
        assertEquals(67, PaRatingAreaCatalog.counties.size)
        assertEquals(67, PaRatingAreaCatalog.counties.map { it.county }.distinct().size)
        assertEquals(67, PaRatingAreaCatalog.counties.map { it.fips }.distinct().size)
        assertTrue(
            PaRatingAreaCatalog.counties.all { it.fips.startsWith("42") && it.fips.length == 5 }
        )
    }

    @Test
    fun everyRatingAreaHasCounties() {
        PaRatingAreaCatalog.areas.forEach { area ->
            assertTrue("RA$area is empty", PaRatingAreaCatalog.countiesFor(area).isNotEmpty())
        }
        assertEquals(
            67,
            PaRatingAreaCatalog.areas.sumOf { PaRatingAreaCatalog.countiesFor(it).size }
        )
    }

    @Test
    fun lookupByCountyAndFips() {
        assertEquals(4, PaRatingAreaCatalog.areaForCounty("Allegheny"))
        assertEquals(4, PaRatingAreaCatalog.areaForCounty("  allegheny "))
        assertEquals(4, PaRatingAreaCatalog.areaForFips("42003"))
        assertNull(PaRatingAreaCatalog.areaForCounty("Atlantis"))
        assertNull(PaRatingAreaCatalog.areaForFips("99999"))
    }

    @Test
    fun emptySelectionMeansAllAreas() {
        val state = RatingAreaSheetState()
        assertEquals((1..9).toSet(), state.effectiveAreas)
        assertEquals(67, state.visibleCounties().size)
    }

    @Test
    fun togglingAreasFiltersCounties() {
        var state = RatingAreaSheetState()
        state = state.toggleArea(1)
        assertEquals(setOf(1), state.selectedAreas)
        assertTrue(state.visibleCounties().all { it.ratingArea == 1 })

        state = state.toggleArea(4)
        assertEquals(setOf(1, 4), state.selectedAreas)
        assertEquals(
            PaRatingAreaCatalog.countiesFor(1).size + PaRatingAreaCatalog.countiesFor(4).size,
            state.visibleCounties().size
        )

        state = state.toggleArea(1)
        assertEquals(setOf(4), state.selectedAreas)
    }

    @Test
    fun variancesAreAveragedInExactDecimalsAndSorted() {
        val variances = ratingAreaVariances(PaRateFilings.samples)
        assertTrue(variances.isNotEmpty())
        assertEquals(
            variances.sortedWith(compareBy({ it.ratingArea }, { it.metalTier.ordinal })),
            variances
        )
        variances.forEach { variance ->
            assertTrue(variance.ratingArea in 1..9)
            assertEquals(
                variance.requestedPct.subtract(variance.approvedPct),
                variance.variancePct
            )
        }

        val ra1Silver = variances.first {
            it.ratingArea == 1 && it.metalTier == MetalTier.SILVER
        }
        assertEquals(BigDecimal("17.14"), ra1Silver.requestedPct)
        assertEquals(BigDecimal("15.97"), ra1Silver.approvedPct)
        assertEquals(BigDecimal("1.17"), ra1Silver.variancePct)
    }

    @Test
    fun varianceFilterHonorsSelectedAreas() {
        val onlyRa7 = ratingAreaVariances(PaRateFilings.samples, setOf(7))
        assertTrue(onlyRa7.isNotEmpty())
        assertTrue(onlyRa7.all { it.ratingArea == 7 })
    }
}
