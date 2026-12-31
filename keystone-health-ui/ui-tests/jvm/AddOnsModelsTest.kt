package com.keystone.health.ui.m3.addons

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

// Tests for the model data classes of the 10 add-ons.
class AddOnsModelsTest {

    @Test
    fun testDisputePacketUiState() {
        val state = DisputePacketUiState(
            claimId = "CLAIM-001",
            templates = listOf("NSA", "PA_External"),
            selectedTemplate = "NSA",
            isGenerating = false
        )
        assertEquals("CLAIM-001", state.claimId)
        assertEquals(listOf("NSA", "PA_External"), state.templates)
        assertEquals("NSA", state.selectedTemplate)
        assertEquals(false, state.isGenerating)
    }

    @Test
    fun testRatingAreaCard() {
        val card = RatingAreaCard("RA1", "UPMC", "Individual", 2026, 10.0, 12.5)
        assertEquals("RA1", card.area)
        assertEquals("UPMC", card.carrier)
        assertEquals(2026, card.filingYear)
        assertEquals(10.0, card.requestedPct)
        assertEquals(12.5, card.approvedPct)
    }

    @Test
    fun testNcciPtpPair() {
        val pair = NcciPtpPair("99213", "99214", 1, false, "2020-01-01", "2021-01-01")
        assertEquals("99213", pair.cptA)
        assertEquals(1, pair.modifier)
        assertEquals(false, pair.unbundlingFlag)
    }

    @Test
    fun testMpfsGpiInput() {
        val input = MpfsGpiInput("99213", "PHL", 1000, 2000, 100)
        assertEquals("99213", input.cpt)
        assertEquals(1000, input.allowedCents)
        assertEquals(100, input.sensitivity)
    }

    @Test
    fun testComplianceRule() {
        val rule = ComplianceRule("45 CFR 149", "PASS")
        assertEquals("PASS", rule.status)
    }

    @Test
    fun testDeadlineEvent() {
        val ev = DeadlineEvent("Internal appeal", "2026-01-01", "2026-02-01", 10)
        assertEquals(10, ev.remainingDays)
    }

    @Test
    fun testDirectoryCheck() {
        val check = DirectoryCheck("NPI-1", "In-Network", 0)
        assertEquals("NPI-1", check.npi)
        assertEquals("In-Network", check.claimStatus)
    }

    @Test
    fun testCaseRow() {
        val row = CaseRow("Case 1", "Draft", 1000, 2000)
        assertEquals("Draft", row.state)
        assertEquals(1000, row.disputedCents)
    }

    @Test
    fun testRightsItem() {
        val item = RightsItem("FAP eligibility", true, "Eligible")
        assertEquals(true, item.eligible)
    }

    @Test
    fun testExportFormat() {
        val fmt = ExportFormat("PDF")
        assertEquals("PDF", fmt.name)
    }

    @Test
    fun testBundleDigestRow() {
        val row = BundleDigestRow("packet.md", "abc123", true)
        assertTrue(row.verified)
    }
}
