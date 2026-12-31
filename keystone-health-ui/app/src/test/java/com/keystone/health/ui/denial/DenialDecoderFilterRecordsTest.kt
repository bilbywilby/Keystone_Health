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
            filingWindowDays = 30,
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
        val filteredDuplicatedInput = DenialDecoderTestFixtures.filterRecords(
            rawQuery = "N130",
            records = duplicatedInput
        )
        assertEquals(duplicatedInput, filteredDuplicatedInput)
    }
}