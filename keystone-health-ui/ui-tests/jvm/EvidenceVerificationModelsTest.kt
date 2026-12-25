package com.keystone.health.ui.v13

// JVM unit tests for the evidence packet verification engine (#8).
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class EvidenceVerificationModelsTest {

    private val today = "2026-12-21"

    private val rows: List<TimelineRow> = timelineFor(
        listOf(
            DeadlineItem("dl-1", "File internal appeal", "2027-01-04", DeadlineKind.APPEAL_WINDOW),
            DeadlineItem("dl-2", "Upload itemized bill", "2027-01-10", DeadlineKind.DOCUMENT_REQUEST)
        ),
        today
    )

    @Test
    fun buildChecklistExportIsDeterministicAndMatchesTheExportedText() {
        val a = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.EN, today)
        val b = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.EN, today)

        assertEquals(a.canonicalPayload, b.canonicalPayload)
        assertEquals(a.sha256Hex, b.sha256Hex)
        assertEquals(64, a.sha256Hex.length)
        assertTrue(a.sha256Hex.matches(Regex("^[0-9a-f]{64}$")))
        assertEquals(disputeChecklistText(rows, V13Language.EN), a.canonicalPayload)
        assertEquals(listOf("dl-1", "dl-2"), a.items.map { it.id })
        assertTrue(a.items.all { it.included })
    }

    @Test
    fun languageChangesThePayloadAndDigest() {
        val english = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.EN, today)
        val spanish = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.ES, today)

        assertNotEquals(english.canonicalPayload, spanish.canonicalPayload)
        assertNotEquals(english.sha256Hex, spanish.sha256Hex)
        assertTrue(spanish.canonicalPayload.contains("Esto no es asesoría legal."))
    }

    @Test
    fun verifyDigestAcceptsPrefixUppercaseAndWhitespace() {
        val export = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.EN, today)
        val pasted = "  SHA256:${export.sha256Hex.uppercase()} \n"
        val result = EvidenceVerificationEngine.verifyDigest(export.sha256Hex, pasted)

        assertTrue(result is DigestVerificationState.Valid)
        assertEquals(
            export.sha256Hex,
            (result as DigestVerificationState.Valid).normalizedDigest
        )
    }

    @Test
    fun verifyDigestIsIdleWhenBlank() {
        val export = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.EN, today)
        assertEquals(
            DigestVerificationState.Idle,
            EvidenceVerificationEngine.verifyDigest(export.sha256Hex, "   ")
        )
    }

    @Test
    fun verifyDigestRejectsShortAndNonHex() {
        val export = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.EN, today)
        assertTrue(
            EvidenceVerificationEngine.verifyDigest(export.sha256Hex, "abcd1234") is
                DigestVerificationState.InvalidFormat
        )
        assertTrue(
            EvidenceVerificationEngine.verifyDigest(export.sha256Hex, "z".repeat(64)) is
                DigestVerificationState.InvalidFormat
        )
    }

    @Test
    fun verifyDigestMismatchesOnASingleChangedCharacter() {
        val export = EvidenceVerificationEngine.buildChecklistExport(rows, V13Language.EN, today)
        val tampered = if (export.sha256Hex.first() == '0') {
            "1" + export.sha256Hex.drop(1)
        } else {
            "0" + export.sha256Hex.drop(1)
        }
        assertTrue(
            EvidenceVerificationEngine.verifyDigest(export.sha256Hex, tampered) is
                DigestVerificationState.Mismatch
        )
    }

    @Test
    fun normalizeDigestStripsPrefixAndWhitespace() {
        assertEquals(
            "abc123",
            EvidenceVerificationEngine.normalizeDigest(" sha256: ABC 123 \n")
        )
    }
}
