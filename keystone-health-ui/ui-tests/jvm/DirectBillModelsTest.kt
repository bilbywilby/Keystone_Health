package com.keystone.health.ui.m3.directbill

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DirectBillModelsTest {
    @Test
    fun directBillLineModelsPreserveExactCents() {
        val line = DirectBillUiLine("L1", "99213", "Office visit", 12500, 10000, 9800, true)
        assertEquals(12500, line.billedCents)
        assertTrue(line.flagged)
    }

    @Test
    fun directBillStateStartsWithManifestUnverified() {
        val state = DirectBillUiState("Pennsylvania Hospital", emptyList())
        assertFalse(state.manifestVerified)
        assertFalse(state.isAnalyzing)
    }
}
