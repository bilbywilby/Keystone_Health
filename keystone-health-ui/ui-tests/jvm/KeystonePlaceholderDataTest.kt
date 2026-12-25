package com.keystone.health.ui.audit

// JVM unit tests for the live-shaped placeholder ledger snapshots. Runs with
// the Compose dependencies on the classpath in CI (./gradlew test).

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class KeystonePlaceholderDataTest {

    private val piiPatterns = listOf(
        Regex("""\b\d{3}-\d{2}-\d{4}\b"""),
        Regex("""\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"""),
        Regex("""\b\d{3}[-.]\d{3}[-.]\d{4}\b""")
    )

    private fun allText(claim: ClaimAuditRecord): List<String> =
        buildList {
            add(claim.claimId)
            add(claim.providerName)
            add(claim.carrierName)
            addAll(claim.statuteCitations)
            claim.lineItems.forEach {
                add(it.lineId)
                add(it.cptCode)
                add(it.description)
                it.flagNote?.let { note -> add(note) }
            }
        }

    @Test
    fun claimsAreNonEmptyUniqueAndInternallyConsistent() {
        val claims = KeystonePlaceholderData.claims
        assertTrue(claims.isNotEmpty())
        assertEquals(claims.size, claims.map { it.claimId }.distinct().size)

        claims.forEach { claim ->
            assertTrue(claim.totalAllowedCents <= claim.totalBilledCents)
            assertTrue(claim.patientResponsibilityCents <= claim.totalAllowedCents)
            assertEquals(claim.totalBilledCents, claim.lineItems.sumOf { it.billedCents })
            assertEquals(claim.totalAllowedCents, claim.lineItems.sumOf { it.allowedCents })
            assertTrue(claim.ratingArea.matches(Regex("^RA[1-9]$")))
            assertTrue(claim.serviceDate.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$")))
            assertTrue(claim.appealDeadline.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$")))
            assertTrue(claim.lineItems.isNotEmpty())
        }
    }

    @Test
    fun claimsSpanEveryAuditStatus() {
        val statuses = KeystonePlaceholderData.claims.map { it.status }.toSet()
        assertEquals(AuditStatus.entries.toSet(), statuses)
    }

    @Test
    fun placeholderDataCarriesNoPiiPatterns() {
        KeystonePlaceholderData.claims.forEach { claim ->
            allText(claim).forEach { text ->
                piiPatterns.forEach { pattern ->
                    assertFalse(
                        "placeholder text looks like PII: $text",
                        pattern.containsMatchIn(text)
                    )
                }
            }
        }
    }

    @Test
    fun provenanceIsExplicit() {
        assertTrue(KeystonePlaceholderData.IS_PLACEHOLDER)
        assertTrue(KeystonePlaceholderData.SOURCE_LABEL.contains("Synthetic"))
        val summary = KeystonePlaceholderData.integritySummary
        assertEquals(KeystonePlaceholderData.claims.size, summary.localClaimCount)
        assertTrue(summary.lastVerifiedTimestamp.contains("Placeholder"))
        assertEquals(KeystonePlaceholderData.RULESET_VERSION, summary.offlineRulesetVersion)
    }

    @Test
    fun rateFilingsAreExposedForTheRateExplorer() {
        assertTrue(KeystonePlaceholderData.rateFilings.isNotEmpty())
        assertEquals(PaRateFilings.samples, KeystonePlaceholderData.rateFilings)
    }
}
