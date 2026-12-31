package com.keystone.health.denial

import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

class FilterQueryTest {

    private fun sampleRecords(): List<DenialRecord> = listOf(
        DenialRecord(
            code = "PR-96",
            shortTitle = "Non-covered charge",
            title = "Non-covered service",
            plainMeaning = "Service is excluded under benefit terms.",
            rarcCodes = listOf("N386"),
            appealWindowDays = 180,
        ),
        DenialRecord(
            code = "CO-50",
            shortTitle = "Not medically necessary",
            title = "Non-covered medical necessity denial",
            plainMeaning = "Payer determined service was not medically necessary.",
            rarcCodes = listOf("N130", "MA63"),
            appealWindowDays = 180,
        ),
        DenialRecord(
            code = "N130",
            shortTitle = "Missing claim info",
            title = "Incomplete claim submission",
            plainMeaning = "Required attachment or modifier missing.",
            rarcCodes = listOf("N130"),
            appealWindowDays = 60,
        ),
        DenialRecord(
            code = "OA-23",
            shortTitle = "Prior payer impact",
            title = "Impact of prior payer adjudication",
            plainMeaning = "Secondary claim references N130 remark.",
            rarcCodes = listOf("N130"),
            appealWindowDays = 90,
        ),
    )

    @Test
    fun exactCodeAndRarcUnion_returnsPrimaryAndCrossReferencedRecords() {
        val records = sampleRecords()
        val result = records.filterRecords(FilterQuery(raw = "n130"))
        assertEquals(listOf("CO-50", "N130", "OA-23"), result.map { it.code })
    }

    @Test
    fun pr96Isolation_excludesSubstringMatchesLikeNonCovered() {
        val records = sampleRecords()
        val result = records.filterRecords(FilterQuery(raw = "pr-96"))
        assertEquals(1, result.size)
        assertEquals("PR-96", result.first().code)
    }

    @Test
    fun substringFallback_matchesTitleShortTitleOrPlainMeaningWhenNoCodeHits() {
        val records = sampleRecords()
        val result = records.filterRecords(FilterQuery(raw = "non-covered"))
        assertEquals(listOf("PR-96", "CO-50"), result.map { it.code })
    }

    @Test
    fun blankQuery_deduplicatesByCanonicalCodeByDefault() {
        val base = sampleRecords()
        val duplicatePrimary = base.first().copy(plainMeaning = "Duplicate entry")
        val input = base + duplicatePrimary
        val result = input.filterRecords(FilterQuery(raw = "   "))
        assertEquals(listOf("PR-96", "CO-50", "N130", "OA-23"), result.map { it.code })
    }

    @Test
    fun preserveInputInstances_retainsDuplicateObjectReferencesInOrder() {
        val n130Record = sampleRecords()[2]
        val oa23Record = sampleRecords()[3]
        val input = listOf(n130Record, n130Record, oa23Record)
        val result = input.filterRecords(
            FilterQuery(
                raw = "N130",
                dedupeMode = DedupeMode.PRESERVE_INPUT_INSTANCES,
            ),
        )
        assertEquals(3, result.size)
        assertSame(n130Record, result[0])
        assertSame(n130Record, result[1])
        assertSame(oa23Record, result[2])
    }

    @Test
    fun emptyInput_returnsEmptyListWithoutError() {
        val result = emptyList<DenialRecord>().filterRecords(FilterQuery(raw = "PR-96"))
        assertTrue(result.isEmpty())
    }
}
