package com.antigem.auditutils

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ExportManifestBuilderHardeningTest {

    private val validSha = "a".repeat(64)

    @Test
    fun buildLines_normalizesAndSortsPaths() {
        val lines = ExportManifestBuilder.buildLines(
            listOf(
                ExportManifestBuilder.ManifestEntry("z/pkt.md", "B".repeat(64)),
                ExportManifestBuilder.ManifestEntry("a/pkt.json", validSha),
            )
        )
        assertEquals("z/pkt.md", lines[1].substringAfter("  "))
        assertTrue(lines[0].startsWith(validSha))
    }

    @Test(expected = IllegalArgumentException::class)
    fun buildLines_rejectsUnsafeTraversalPath() {
        ExportManifestBuilder.buildLines(
            listOf(ExportManifestBuilder.ManifestEntry("../secret.md", validSha))
        )
    }

    @Test(expected = IllegalArgumentException::class)
    fun buildLines_rejectsShortDigest() {
        ExportManifestBuilder.buildLines(
            listOf(ExportManifestBuilder.ManifestEntry("packet.md", "abc123"))
        )
    }

    @Test
    fun parseManifest_reportsAllRejectedRowReasons() {
        val result = ExportManifestBuilder.parseManifest(
            listOf(
                "bad-row",
                "abc  packet.md",
                "${validSha}  ../secret.md",
                "${validSha}  %2e%2e%2fsecret.md",
                "${validSha}  safe\\..\\secret.md",
                "${validSha}  packet.md",
            )
        )
        assertEquals(1, result.valid.size)
        assertEquals(5, result.rejectedRows)
        assertEquals(1, result.rejected.count { it.reason == ExportManifestBuilder.RejectionReason.MALFORMED_ROW })
        assertEquals(1, result.rejected.count { it.reason == ExportManifestBuilder.RejectionReason.INVALID_SHA256 })
        assertEquals(1, result.rejected.count { it.reason == ExportManifestBuilder.RejectionReason.UNSAFE_PATH })
        assertEquals(2, result.rejected.count { it.reason == ExportManifestBuilder.RejectionReason.ENCODING_ATTACK })
    }

    @Test
    fun parseManifest_rejectsDuplicateConflictingDigests() {
        val result = ExportManifestBuilder.parseManifest(
            listOf(
                "${validSha}  packet.md",
                "${"b".repeat(64)}  packet.md",
            )
        )
        assertEquals(1, result.valid.size)
        assertEquals(1, result.rejectedRows)
        assertEquals(ExportManifestBuilder.RejectionReason.DUPLICATE_CONFLICT, result.rejected[0].reason)
    }

    @Test
    fun parseLines_dropsInvalidShaAndUnsafePaths() {
        val entries = ExportManifestBuilder.parseLines(
            listOf(
                "${validSha}  packet.md",
                "abc  ../packet.md",
            )
        )
        assertEquals(1, entries.size)
        assertEquals("packet.md", entries[0].path)
    }
}
