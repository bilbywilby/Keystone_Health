package com.keystone.health.ui.v13

// JVM unit tests for the Statute Radar registry and scoring.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class StatuteRadarModelsTest {

    @Test
    fun catalogEntriesAreUniqueAndBilingual() {
        val entries = StatuteCatalog.entries
        assertTrue(entries.isNotEmpty())
        assertEquals(entries.size, entries.map { it.id }.distinct().size)
        entries.forEach { entry ->
            assertTrue(entry.citation.isNotBlank())
            assertTrue(entry.title(V13Language.EN).isNotBlank())
            assertTrue(entry.title(V13Language.ES).isNotBlank())
            assertNotEquals(entry.title(V13Language.EN), entry.title(V13Language.ES))
            assertTrue(entry.summary(V13Language.EN).isNotBlank())
            assertTrue(entry.summary(V13Language.ES).isNotBlank())
            assertTrue(entry.topics.isNotEmpty())
        }
    }

    @Test
    fun searchIsCaseInsensitiveAndTopicAware() {
        val lower = StatuteCatalog.search("breast")
        val upper = StatuteCatalog.search("BREAST")
        assertEquals(lower, upper)
        assertEquals("act-52-breast", lower.first().entry.id)

        val collectionIds = StatuteCatalog.search("collection").map { it.entry.id }
        assertTrue(collectionIds.contains("fdcpa-validation"))
        assertTrue(collectionIds.contains("fceua"))
        assertTrue(collectionIds.contains("irc-501r"))
    }

    @Test
    fun emptyOrUnknownQueriesReturnNothing() {
        assertTrue(StatuteCatalog.search("").isEmpty())
        assertTrue(StatuteCatalog.search("   ").isEmpty())
        assertTrue(StatuteCatalog.search("zzzz-no-such-law").isEmpty())
        // Every token must match.
        assertTrue(StatuteCatalog.search("breast nonexistentword").isEmpty())
    }

    @Test
    fun titleMatchesOutrankSummaryMatches() {
        val results = StatuteCatalog.search("validation")
        assertTrue(results.isNotEmpty())
        assertEquals("fdcpa-validation", results.first().entry.id)
        assertTrue(results.first().score >= results.last().score)
    }

    @Test
    fun resultsAreDeterministicAndSortedByScore() {
        val first = StatuteCatalog.search("collection")
        val second = StatuteCatalog.search("collection")
        assertEquals(first, second)
        assertTrue(first.zipWithNext().all { (a, b) -> a.score >= b.score })
    }

    @Test
    fun suggestedTopicsAreDistinctAndSorted() {
        val topics = StatuteCatalog.suggestTopics("collection")
        assertEquals(topics.distinct(), topics)
        assertEquals(topics.sorted(), topics)
        assertTrue(topics.contains("collection"))
        assertTrue(topics.contains("debt"))
        assertTrue(StatuteCatalog.suggestTopics("").isEmpty())
    }
}
