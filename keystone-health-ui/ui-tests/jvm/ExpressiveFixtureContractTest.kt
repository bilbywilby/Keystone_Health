package com.keystone.health.ui.m3.expressive

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files
import java.nio.file.Path

class ExpressiveFixtureContractTest {
    @Test
    fun catalogSourceUsesOnlyM3SurfaceNamesAndNoWebStorageAPIs() {
        val catalog = Files.readString(Path.of("../ui/m3/expressive/KeystoneExpressiveAddOns.kt"))
        assertTrue(catalog.contains("LazyColumn"))
        assertTrue(catalog.contains("Card"))
        assertTrue(catalog.contains("AssistChip"))
        assertTrue(!catalog.contains("localStorage"))
        assertTrue(!catalog.contains("IndexedDB"))
    }

    @Test
    fun expectedTenIdsRemainStable() {
        val expected = setOf(
            "triage-hub", "rate-comparator", "intake-redaction", "appeal-timeline",
            "benchmark-confidence", "audit-progress", "rate-exhibit", "billed-allowed-diff",
            "denial-matrix", "evidence-attestation",
        )
        assertEquals(expected, KeystoneExpressiveAddOns.map { it.id }.toSet())
    }
}
