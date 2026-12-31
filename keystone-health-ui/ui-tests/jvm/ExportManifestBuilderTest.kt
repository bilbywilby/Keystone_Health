package com.antigem.auditutils

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ExportManifestBuilderTest {

    @Test
    fun testBuildLinesSortsByPath() {
        val entries = listOf(
            ExportManifestBuilder.ManifestEntry("b.txt", "bb"),
            ExportManifestBuilder.ManifestEntry("a.txt", "aa")
        )
        val lines = ExportManifestBuilder.buildLines(entries)
        assertEquals(listOf("aa  a.txt", "bb  b.txt"), lines)
    }

    @Test
    fun testParseLines() {
        val lines = listOf("aa  a.txt", "bb  b.txt")
        val entries = ExportManifestBuilder.parseLines(lines)
        assertEquals(2, entries.size)
        assertEquals("a.txt", entries[0].path)
        assertEquals("aa", entries[0].sha256Hex)
        assertTrue(lines[0].startsWith("aa  a.txt"))
    }
}
