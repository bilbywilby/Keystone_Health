package com.keystone.health.ui.denial

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DenialDecoderFilterRecordsTest {

    @Test
    fun filterRecords_whitespaceOnlyQuery_returnsAllRecords() {
        val result = DenialDecoderTestFixtures.filterRecords("   \t\n  ")

        assertEquals(DenialDecoderTestFixtures.standardRecords, result)
    }

    @Test
    fun filterRecords_lowercaseQuery_matchesCodeAndTitleCaseInsensitively() {
        val byCode = DenialDecoderTestFixtures.filterRecords("  pr-96\n")
        assertEquals(listOf(DenialDecoderTestFixtures.pr96NonCovered), byCode)

        val byTitle = DenialDecoderTestFixtures.filterRecords("fee schedule")
        assertEquals(listOf(DenialDecoderTestFixtures.co45FeeSchedule), byTitle)
    }

    @Test
    fun filterRecords_rarcOnlyQuery_matchesRecordsByQualifier() {
        val ma130Matches = DenialDecoderTestFixtures.filterRecords("  ma130 ")
        assertEquals(listOf(DenialDecoderTestFixtures.pr96NonCovered), ma130Matches)

        val n130Matches = DenialDecoderTestFixtures.filterRecords("n130")
        assertEquals(
            listOf(
                DenialDecoderTestFixtures.co45FeeSchedule,
                DenialDecoderTestFixtures.oa23PriorPayer
            ),
            n130Matches
        )
    }

    @Test
    fun filterRecords_emptyRecordList_returnsEmptyListForAnyQuery() {
        assertTrue(
            DenialDecoderTestFixtures.filterRecords("", records = emptyList()).isEmpty()
        )
        assertTrue(
            DenialDecoderTestFixtures.filterRecords("   ", records = emptyList()).isEmpty()
        )
        assertTrue(
            DenialDecoderTestFixtures.filterRecords("PR-96", records = emptyList()).isEmpty()
        )
        assertTrue(
            DenialDecoderTestFixtures.filterRecords("MA130", records = emptyList()).isEmpty()
        )
    }

    @Test
    fun filterRecords_duplicateAndDualFieldMatches_preserveOrderWithoutDuplicates() {
        val dualMatchRecord = DenialCodeRecord(
            code = "N130",
            title = "Claim/service denied because of missing attachment",
            plainMeaning = "Code and RARC qualifier share the N130 identifier.",
            statutoryNote = "Verify attachment receipt before re-staging.",
            rarcCodes = listOf("N130", "MA130"),
            appealWindowDays = 30,
            suggestedForm = "KH-09"
        )
        val recordsWithDualMatch = listOf(
            DenialDecoderTestFixtures.co45FeeSchedule,
            dualMatchRecord,
            DenialDecoderTestFixtures.oa23PriorPayer
        )

        val firstPass = DenialDecoderTestFixtures.filterRecords(
            rawQuery = "n130",
            records = recordsWithDualMatch
        )
        val secondPass = DenialDecoderTestFixtures.filterRecords(
            rawQuery = "n130",
            records = recordsWithDualMatch
        )

        assertEquals(
            listOf(
                DenialDecoderTestFixtures.co45FeeSchedule,
                dualMatchRecord,
                DenialDecoderTestFixtures.oa23PriorPayer
            ),
            firstPass
        )
        assertEquals(1, firstPass.count { it === dualMatchRecord })
        assertEquals(firstPass, secondPass)

        // Input-level duplicate records remain in their original relative order under current filter semantics.
        val duplicatedInput = listOf(dualMatchRecord, dualMatchRecord)
        val filteredDuplicatedInput = duplicatedInput.filterDenialRecords(
            DenialFilterQuery("N130", DenialDedupeMode.PRESERVE_INPUT_INSTANCES)
        )
        assertEquals(duplicatedInput, filteredDuplicatedInput)
    }

    @Test
    fun filterRecords_expandedRecords_withVariousQueries() {
        val records = DenialDecoderTestFixtures.expandedRecords

        // Whitespace-only query returns all records
        val wsResult = DenialDecoderTestFixtures.filterRecords("   \t\n  ", records = records)
        assertEquals(records.size, wsResult.size)

        // CO-16 query matches by code
        val co16Result = DenialDecoderTestFixtures.filterRecords("CO-16", records = records)
        assertEquals(1, co16Result.size)
        assertEquals("CO-16", co16Result[0].code)

        // N130 RARC query matches N130-related records (n130RelatedPlan and ma130BalanceBill)
        val n130Result = DenialDecoderTestFixtures.filterRecords("N130", records = records)
        assertTrue(
            "Expected at least 2 N130-related records, got ${n130Result.size}: ${n130Result.map { it.code }}",
            n130Result.size >= 2,
        )

        // PR-96 query matches by code (lowercase)
        val pr96Result = DenialDecoderTestFixtures.filterRecords("pr-96", records = records)
        assertEquals(1, pr96Result.size)
        assertEquals("PR-96", pr96Result[0].code)

        // oa23 query matches by title substring
        val oaResult = DenialDecoderTestFixtures.filterRecords("coordination", records = records)
        assertTrue(
            "Expected OA-23 in results: ${oaResult.map { it.code }}",
            oaResult.any { it.code == "OA-23" },
        )

        // Empty query with non-empty records returns all records
        val emptyResult = DenialDecoderTestFixtures.filterRecords("", records = records)
        assertEquals(records.size, emptyResult.size)
    }
}