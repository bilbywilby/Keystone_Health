package com.keystone.health.ui.audit

// Advanced "live-shaped" placeholder data for the Keystone Health UI.
//
// Everything here is synthetic: no real member, claim or provider payment data.
// Records carry the same shape as the local SQLite ledger snapshots the app is
// designed to read, with explicit provenance metadata, so the screens can be
// exercised end to end before the Chaquopy/SQLite data source is connected.
//
// Replace this object with a repository backed by the local ledger; the
// composables only need immutable List<ClaimAuditRecord> snapshots.

object KeystonePlaceholderData {

    const val IS_PLACEHOLDER: Boolean = true
    const val SOURCE_LABEL: String = "Synthetic placeholder dataset - no real member data"
    const val GENERATED_AT_ISO: String = "2026-12-22"
    const val RULESET_VERSION: String = "PA-PY2027-v2.1"

    private fun line(
        id: String,
        cpt: String,
        description: String,
        units: Int,
        billed: Long,
        allowed: Long,
        benchmark: Long,
        note: String? = null
    ): ClaimLineItem {
        require(allowed <= billed) { "line $id: allowed must not exceed billed" }
        return ClaimLineItem(
            lineId = id,
            cptCode = cpt,
            description = description,
            units = units,
            billedCents = billed,
            allowedCents = allowed,
            benchmarkCents = benchmark,
            flagNote = note
        )
    }

    /**
     * Totals are derived from the line items, so the ledger snapshot is
     * internally consistent: billed/allowed always equal the sum of the lines,
     * and patient responsibility is the allowed amount minus a modeled
     * three-quarter plan payment.
     */
    private fun claim(
        claimId: String,
        provider: String,
        carrier: String,
        area: String,
        serviceDate: String,
        deadline: String,
        status: AuditStatus,
        citations: List<String>,
        lines: List<ClaimLineItem>
    ): ClaimAuditRecord {
        val billed = lines.sumOf { it.billedCents }
        val allowed = lines.sumOf { it.allowedCents }
        return ClaimAuditRecord(
            claimId = claimId,
            providerName = provider,
            carrierName = carrier,
            ratingArea = area,
            serviceDate = serviceDate,
            appealDeadline = deadline,
            status = status,
            totalBilledCents = billed,
            totalAllowedCents = allowed,
            patientResponsibilityCents = allowed - allowed / 4,
            statuteCitations = citations,
            lineItems = lines
        )
    }

    val claims: List<ClaimAuditRecord> = listOf(
        claim(
            claimId = "CLM-PA-0001",
            provider = "Penn Medicine",
            carrier = "Independence Blue Cross",
            area = "RA2",
            serviceDate = "2026-11-04",
            deadline = "2027-01-03",
            status = AuditStatus.FLAGGED_OVERCHARGE,
            citations = listOf("45 CFR 149.110", "PA Act 146"),
            lines = listOf(
                line("L1-1", "99214", "Office visit, established patient", 1, 24500, 13200, 12000, "Benchmark variance flagged"),
                line("L1-2", "93000", "Electrocardiogram with interpretation", 1, 8000, 4200, 4000)
            )
        ),
        claim(
            claimId = "CLM-PA-0002",
            provider = "UPMC Presbyterian",
            carrier = "UPMC Health Plan",
            area = "RA7",
            serviceDate = "2026-10-21",
            deadline = "2027-01-19",
            status = AuditStatus.APPEAL_WINDOW_OPEN,
            citations = listOf("45 CFR 149.620"),
            lines = listOf(
                line("L2-1", "27447", "Total knee arthroplasty", 1, 840000, 520000, 505000),
                line("L2-2", "99232", "Subsequent hospital care", 2, 36000, 21000, 20000)
            )
        ),
        claim(
            claimId = "CLM-PA-0003",
            provider = "Geisinger Medical Center",
            carrier = "Geisinger Health Plan",
            area = "RA5",
            serviceDate = "2026-12-01",
            deadline = "2027-01-30",
            status = AuditStatus.NEEDS_EOB,
            citations = listOf("26 U.S.C. 501(r)"),
            lines = listOf(
                line("L3-1", "74177", "CT abdomen and pelvis with contrast", 1, 120000, 68000, 64000)
            )
        ),
        claim(
            claimId = "CLM-PA-0004",
            provider = "Lehigh Valley Hospital",
            carrier = "Highmark Blue Cross Blue Shield",
            area = "RA4",
            serviceDate = "2026-09-15",
            deadline = "2026-12-14",
            status = AuditStatus.VERIFIED,
            citations = listOf("PA SB 1071"),
            lines = listOf(
                line("L4-1", "93000", "Electrocardiogram with interpretation", 1, 6000, 3500, 3500)
            )
        ),
        claim(
            claimId = "CLM-PA-0005",
            provider = "Jefferson Health",
            carrier = "Aetna",
            area = "RA1",
            serviceDate = "2026-08-03",
            deadline = "2026-11-01",
            status = AuditStatus.APPEAL_WINDOW_OPEN,
            citations = listOf("FCEUA", "15 U.S.C. 1692g"),
            lines = listOf(
                line("L5-1", "99285", "Emergency department visit, high complexity", 1, 185000, 90000, 85000),
                line("L5-2", "71046", "Chest X-ray, two views", 1, 18000, 9000, 8500)
            )
        ),
        claim(
            claimId = "CLM-PA-0006",
            provider = "St. Luke's University Health Network",
            carrier = "Capital Blue Cross",
            area = "RA3",
            serviceDate = "2026-11-19",
            deadline = "2027-02-17",
            status = AuditStatus.FLAGGED_OVERCHARGE,
            citations = listOf("45 CFR 149.410"),
            lines = listOf(
                line("L6-1", "71046", "Chest X-ray, two views", 1, 42000, 21000, 19000, "Benchmark variance flagged"),
                line("L6-2", "80053", "Comprehensive metabolic panel", 1, 18000, 9000, 8500)
            )
        ),
        claim(
            claimId = "CLM-PA-0007",
            provider = "Allegheny Health Network",
            carrier = "AmeriHealth",
            area = "RA8",
            serviceDate = "2026-06-10",
            deadline = "2026-09-08",
            status = AuditStatus.VERIFIED,
            citations = listOf("PA Act 52 of 2025"),
            lines = listOf(
                line("L7-1", "77067", "Screening mammography, bilateral", 1, 52000, 40000, 40000, "SB 88: $0 cost sharing expected")
            )
        ),
        claim(
            claimId = "CLM-PA-0008",
            provider = "Children's Hospital of Philadelphia",
            carrier = "Aetna Better Health",
            area = "RA9",
            serviceDate = "2026-12-02",
            deadline = "2027-01-31",
            status = AuditStatus.NEEDS_EOB,
            citations = listOf("26 CFR 1.501(r)-6"),
            lines = listOf(
                line("L8-1", "99213", "Office visit, established patient", 1, 15000, 9000, 8800)
            )
        )
    )

    val rateFilings: List<PaRateFiling> = PaRateFilings.samples

    val integritySummary: AuditIntegritySummary = AuditIntegritySummary(
        manifestVerified = true,
        offlineRulesetVersion = RULESET_VERSION,
        localClaimCount = claims.size,
        lastVerifiedTimestamp = "Placeholder dataset generated $GENERATED_AT_ISO"
    )
}
