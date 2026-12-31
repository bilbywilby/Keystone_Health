package com.keystone.health.ui.m3.addons

import org.junit.Assert.assertEquals
import org.junit.Test

// Tests for the model data classes of the 10 wildcard add-ons.
class NewAddOnsModelsTest {

    @Test
    fun testComplianceEvent() {
        val ev = ComplianceEvent("No Surprises Act", "2026-01-01T00:00:00Z", "Upcoming")
        assertEquals("No Surprises Act", ev.eventName)
        assertEquals("2026-01-01T00:00:00Z", ev.effectiveDateIsoUtc)
        assertEquals("Upcoming", ev.status)
    }

    @Test
    fun testRateGridCell() {
        val cell = RateGridCell("RA1", "99213", 150.5)
        assertEquals("RA1", cell.ratingArea)
        assertEquals("99213", cell.serviceType)
        assertEquals(150.5, cell.rate)
    }

    @Test
    fun testCopilotSuggestion() {
        val s = CopilotSuggestion("NSA", "Claim matches NSA criteria")
        assertEquals("NSA", s.template)
        assertEquals("Claim matches NSA criteria", s.rationale)
    }

    @Test
    fun testPatientRight() {
        val r = PatientRight("Balance billing protection", "You cannot be billed for out-of-network services", "See policy")
        assertEquals("Balance billing protection", r.name)
        assertEquals("You cannot be billed for out-of-network services", r.summary)
    }

    @Test
    fun testCarrierMetric() {
        val m = CarrierMetric("UPMC", "In-Network", "Yes")
        assertEquals("UPMC", m.carrier)
        assertEquals("In-Network", m.metricName)
        assertEquals("Yes", m.value)
    }

    @Test
    fun testFilingProjection() {
        val p = FilingProjection(2026, 100000L, 80000L, 20000L)
        assertEquals(2026, p.year)
        assertEquals(100000L, p.totalBilledCents)
        assertEquals(80000L, p.totalAllowedCents)
        assertEquals(20000L, p.patientCents)
    }

    @Test
    fun testEobLineItem() {
        val line = EobLineItem("Office visit", "Match")
        assertEquals("Office visit", line.description)
        assertEquals("Match", line.status)
    }

    @Test
    fun testNpiRecord() {
        val rec = NpiRecord("NPI-123", "Dr. Smith", "General", "Philadelphia")
        assertEquals("NPI-123", rec.npi)
        assertEquals("Dr. Smith", rec.name)
        assertEquals("Philadelphia", rec.county)
    }

    @Test
    fun testChecklistItem() {
        val item = ChecklistItem("Provide required notice", true)
        assertEquals("Provide required notice", item.text)
        assertEquals(true, item.completed)
    }

    @Test
    fun testCostCategory() {
        val c = CostCategory("Total billed", 100.0)
        assertEquals("Total billed", c.name)
        assertEquals(100.0, c.percent)
    }
}
