package com.keystone.health.ui.audit

// JVM tests for the claim envelope schema version (Kotlin/Python parity).

import org.junit.Assert.assertEquals
import org.junit.Test

class ClaimAuditSchemaVersionTest {

    private fun record(schemaVersion: String? = null): ClaimAuditRecord {
        val base = ClaimAuditRecord(
            claimId = "CLM-PARITY-1",
            providerName = "Example Community Hospital",
            carrierName = "Example Health Plan",
            ratingArea = "RA4",
            serviceDate = "2026-11-19",
            appealDeadline = "2027-01-06",
            status = AuditStatus.VERIFIED,
            totalBilledCents = 60_000L,
            totalAllowedCents = 30_000L,
            patientResponsibilityCents = 22_500L,
            statuteCitations = listOf("45 CFR 149.410"),
            lineItems = emptyList()
        )
        return if (schemaVersion == null) base else base.copy(schemaVersion = schemaVersion)
    }

    @Test
    fun defaultVersionMatchesThePythonSchemaVersion() {
        // Keep in sync with SCHEMA_VERSION in keystone-audit src/schema.py.
        assertEquals("1.3", ClaimAuditRecord.SCHEMA_VERSION)
        assertEquals("1.3", record().schemaVersion)
    }

    @Test
    fun futureMinorVersionIsAccepted() {
        assertEquals("1.9", record("1.9").schemaVersion)
    }

    @Test(expected = IllegalArgumentException::class)
    fun majorVersionTwoIsRejected() {
        record("2.0")
    }

    @Test(expected = IllegalArgumentException::class)
    fun nonVersionStringIsRejected() {
        record("not-a-version")
    }
}
