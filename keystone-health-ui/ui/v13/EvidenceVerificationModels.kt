package com.keystone.health.ui.v13

// Evidence packet verification models (add-on #8): canonical checklist export,
// SHA-256 fingerprint and a sealed verification state with constant-time
// comparison. Pure Kotlin/JDK: no Compose, Android or SQLite handles.

import java.security.MessageDigest

data class EvidenceChecklistItem(
    val id: String,
    val labelEn: String,
    val labelEs: String,
    val included: Boolean,
    val note: String = ""
) {
    fun label(language: V13Language): String = localized(labelEn, labelEs, language)
}

data class EvidencePacketExport(
    val packetId: String,
    val createdIso: String,
    val items: List<EvidenceChecklistItem>,
    val canonicalPayload: String,
    val sha256Hex: String
)

sealed interface DigestVerificationState {
    data object Idle : DigestVerificationState
    data class Valid(val normalizedDigest: String) : DigestVerificationState
    data class Mismatch(val expected: String, val actual: String) : DigestVerificationState
    data class InvalidFormat(val reason: String) : DigestVerificationState
}

object EvidenceVerificationEngine {

    private val hex64Regex = Regex("^[0-9a-f]{64}$")

    /** Trims, lowercases and drops a "sha256:" prefix and inner whitespace. */
    fun normalizeDigest(raw: String): String =
        raw
            .trim()
            .lowercase()
            .removePrefix("sha256:")
            .replace(Regex("\\s+"), "")
            .removePrefix("sha256:")

    fun computeSha256Hex(payload: String): String = sha256Hex(payload)

    /**
     * Fingerprints the checklist exactly as it is exported (so a digest kept
     * with the file verifies that file), and records each row as metadata.
     */
    fun buildChecklistExport(
        rows: List<TimelineRow>,
        language: V13Language,
        createdIso: String
    ): EvidencePacketExport {
        val items = rows.map { row ->
            EvidenceChecklistItem(
                id = row.item.id,
                labelEn = row.item.title,
                labelEs = row.item.title,
                included = true,
                note = row.item.kind.label(language)
            )
        }
        val payload = disputeChecklistText(rows, language)
        return EvidencePacketExport(
            packetId = "keystone-dispute-checklist",
            createdIso = createdIso,
            items = items,
            canonicalPayload = payload,
            sha256Hex = computeSha256Hex(payload)
        )
    }

    fun verifyDigest(
        expectedSha256: String,
        pastedRaw: String
    ): DigestVerificationState {
        val cleaned = normalizeDigest(pastedRaw)
        if (cleaned.isEmpty()) return DigestVerificationState.Idle
        if (!hex64Regex.matches(cleaned)) {
            return DigestVerificationState.InvalidFormat(
                "Expected 64 hexadecimal characters"
            )
        }
        val expectedClean = normalizeDigest(expectedSha256)
        val match = MessageDigest.isEqual(
            expectedClean.toByteArray(Charsets.US_ASCII),
            cleaned.toByteArray(Charsets.US_ASCII)
        )
        return if (match) {
            DigestVerificationState.Valid(cleaned)
        } else {
            DigestVerificationState.Mismatch(expected = expectedClean, actual = cleaned)
        }
    }
}
