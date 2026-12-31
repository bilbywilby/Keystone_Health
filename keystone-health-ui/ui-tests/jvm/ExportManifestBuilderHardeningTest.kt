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
