package com.keystone.health.ui.v13

// JVM unit tests for the audit queue & FAB menu models.
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class AuditQueueModelsTest {

    private val entries = listOf(
        AuditQueueEntry("CLM-B", OverturnStatus.DEADLINE_SOON, "2026-12-23", 33000),
        AuditQueueEntry("CLM-A", OverturnStatus.OVERTURN_ELIGIBLE, "2026-12-26", 44000),
        AuditQueueEntry("CLM-C", OverturnStatus.PENDING_DOCS, "2027-01-10", 2500)
    )

    @Test
    fun summaryIsDeterministicAndBilingual() {
        val english = auditSummaryText(entries, V13Language.EN)
        val spanish = auditSummaryText(entries, V13Language.ES)

        entries.forEach { assertTrue(english.contains(it.claimId)) }
        assertNotEquals(english, spanish)
        assertTrue(auditManifestDigest(entries).matches(Regex("^[0-9a-f]{64}$")))
        assertEquals(auditManifestDigest(entries), auditManifestDigest(entries))
        assertNotEquals(auditManifestDigest(entries), auditManifestDigest(entries.drop(1)))
    }

    @Test
    fun pendingCountTracksUrgentStatuses() {
        assertEquals(2, AuditQueueState(entries = entries).pendingCount)
    }

    @Test
    fun refreshSortsAndReconcilesTheManifest() {
        val initial = AuditQueueState(
            entries = entries,
            manifest = ManifestCheck("a".repeat(64), "b".repeat(64))
        )
        assertFalse(initial.manifest!!.matches)

        val refreshed = refreshedState(initial, "2026-12-21")

        assertEquals(listOf("CLM-B", "CLM-A", "CLM-C"), refreshed.entries.map { it.claimId })
        assertTrue(refreshed.manifest!!.matches)
        assertEquals("2026-12-21", refreshed.lastRefreshedIso)
        assertFalse(refreshed.isRefreshing)
    }

    @Test
    fun addingAnEntryMakesTheManifestStaleUntilRefresh() {
        val digest = auditManifestDigest(entries)
        val state = AuditQueueState(entries = entries, manifest = ManifestCheck(digest, digest))
        assertTrue(state.manifest!!.matches)

        val added = withAddedEntry(
            state,
            AuditQueueEntry("CLM-D", OverturnStatus.UNDER_REVIEW, "2027-02-01", 0)
        )
        assertEquals(4, added.entries.size)
        assertFalse(added.manifest!!.matches)
        assertTrue(refreshedState(added, "2026-12-21").manifest!!.matches)
    }

    @Test
    fun invalidEntryIsRejected() {
        try {
            AuditQueueEntry("", OverturnStatus.UNDER_REVIEW, "2027-01-01", 0)
            fail("expected IllegalArgumentException for a blank claim id")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            AuditQueueEntry("CLM-X", OverturnStatus.UNDER_REVIEW, "01/01/2027", 0)
            fail("expected IllegalArgumentException for a non-ISO date")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun fabActionsAreBilingual() {
        FabAction.entries.forEach { action ->
            assertTrue(action.label(V13Language.EN).isNotBlank())
            assertTrue(action.label(V13Language.ES).isNotBlank())
            assertNotEquals(action.label(V13Language.EN), action.label(V13Language.ES))
        }
    }

    @Test
    fun resourceUrlsAreHttps() {
        assertTrue(PENNIE_URL.startsWith("https://"))
        assertTrue(PID_URL.startsWith("https://"))
    }
}
