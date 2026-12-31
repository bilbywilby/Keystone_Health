package com.keystone.health.ui.denial

import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test

class DenialFilterContractTest {

    private val pr96 = DenialDecoderTestFixtures.pr96NonCovered
    private val co45 = DenialDecoderTestFixtures.co45FeeSchedule
    private val oa23 = DenialDecoderTestFixtures.oa23PriorPayer

    @Test
    fun exactCode_returnsOnlyCanonicalCodeNotBroadTextMatches() {
        val result = listOf(pr96, co45, oa23).filterDenialRecords("pr-96")
        assertEquals(listOf(pr96), result)
    }

    @Test
    fun rarcQuery_returnsPrimaryAndCrossReferencedRecordsInInputOrder() {
        val result = listOf(co45, pr96, oa23).filterDenialRecords("n130")
        assertEquals(listOf(co45, oa23), result)
    }

    @Test
    fun textSearch_isSecondaryAndCanBeUsedWhenNoExactMatchExists() {
        val result = listOf(pr96, co45, oa23).filterDenialRecords("coordination")
        assertEquals(listOf(oa23), result)
    }

    @Test
    fun canonicalDedupe_removesDuplicateCodeReferences() {
        val duplicate = pr96.copy(suggestedForm = "KH-07")
        val result = listOf(pr96, duplicate).filterDenialRecords(
            DenialFilterQuery("PR-96", DenialDedupeMode.BY_CANONICAL_CODE)
        )
        assertEquals(1, result.size)
        assertEquals("PR-96", result[0].code)
    }

    @Test
    fun preserveInstances_keepsDuplicateReferencesExplicitly() {
        val repeated = listOf(pr96, pr96)
        val result = repeated.filterDenialRecords(
            DenialFilterQuery("PR-96", DenialDedupeMode.PRESERVE_INPUT_INSTANCES)
        )
        assertEquals(2, result.size)
        assertSame(pr96, result[0])
        assertSame(pr96, result[1])
    }

    @Test
    fun normalization_removesBlankAndDuplicateRarcValues() {
        assertEquals(listOf("N130", "MA130"), normalizeRarcCodes(listOf(" n130 ", "", "MA130", "n130")))
    }

    @Test
    fun mixedCaseWhitespaceRarc_matchesNormalizedExactQuery() {
        val record = co45.copy(rarcCodes = listOf("  n130  ", " MA63 "))
        assertEquals(listOf(record), listOf(record).filterDenialRecords(" N130 "))
        assertEquals(listOf(record), listOf(record).filterDenialRecords("ma63"))
    }

    @Test
    fun canonicalDedupe_collidesMixedCaseCodesAndPreservesFirst() {
        val first = pr96.copy(code = "PR-96")
        val collision = pr96.copy(code = " pr-96 ", suggestedForm = "KH-04")
        val result = listOf(first, collision).filterDenialRecords(
            DenialFilterQuery("pr-96", DenialDedupeMode.BY_CANONICAL_CODE)
        )
        assertEquals(1, result.size)
        assertSame(first, result[0])
    }

    @Test
    fun preserveInstances_mixedCaseQueryRetainsOriginalOrder() {
        val n130 = co45.copy(code = "N130")
        val oa23Copy = oa23.copy(code = "oa-23")
        val result = listOf(n130, n130, oa23Copy).filterDenialRecords(
            DenialFilterQuery(" n130 ", DenialDedupeMode.PRESERVE_INPUT_INSTANCES)
        )
        assertEquals(2, result.size)
        assertSame(n130, result[0])
        assertSame(n130, result[1])
    }

    @Test
    fun rarcNormalization_isTrimAndCaseInsensitive() {
        val record = co45.copy(rarcCodes = listOf("  n130  "))
        val result = listOf(record).filterDenialRecords("N130")
        assertEquals(listOf(record), result)
    }
}
