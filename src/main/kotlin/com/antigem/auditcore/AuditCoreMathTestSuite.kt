package com.antigem.auditcore

import java.time.LocalDate

private fun assertTrue(condition: Boolean, message: String) {
    if (!condition) throw AssertionError("assertTrue failed: $message")
}

private fun assertEquals(expected: Any?, actual: Any?, label: String = "") {
    if (expected != actual) throw AssertionError("assertEquals failed ($label): expected <$expected> but got <$actual>")
}

private fun assertThrowsIllegalArgument(label: String, block: () -> Unit) {
    try {
        block()
    } catch (e: IllegalArgumentException) {
        return
    }
    throw AssertionError("assertThrowsIllegalArgument failed ($label)")
}

object AuditCoreMathTestSuite {
    fun testMoneyIsExactCents() {
        assertEquals(120_000L, Cents.parse("1,200.00")?.value, "parse 1,200.00")
        assertEquals(120_001L, Cents.parse("$1200.01")?.value, "parse \$1200.01")
        assertEquals(5L, Cents.parse("0.05")?.value, "parse 0.05")
        assertEquals(null, Cents.parse("12.345"), "three decimals rejected")
        assertEquals(null, Cents.parse("abc"), "text rejected")
        assertEquals("$1200.01", Cents(120_001).usd(), "usd text")
        assertEquals("-$5.00", Cents(-500).usd(), "negative usd text")
    }

    fun testRateDeltaRounding() {
        assertEquals(2_500L, rateDeltaBasisPoints(10_000, 12_500), "+25%")
        assertEquals(-2_500L, rateDeltaBasisPoints(10_000, 7_500), "-25%")
        assertEquals(0L, rateDeltaBasisPoints(10_000, 10_000), "no change")
        // 1/3 of a basis point rounds away from zero
        assertEquals(1L, rateDeltaBasisPoints(20_000, 20_001), "half up")
        assertEquals(-1L, rateDeltaBasisPoints(20_000, 19_999), "half down")
        assertThrowsIllegalArgument("zero baseline") { rateDeltaBasisPoints(0, 100) }
    }

    fun testCostShareProjection() {
        // $500 allowed, $300 deductible left, 20% coinsurance, $5000 OOP with $0 paid
        val p = projectCostShare(
            allowed = Cents(50_000),
            remainingDeductible = Cents(30_000),
            coinsuranceBasisPoints = 2_000,
            oopMax = Cents(500_000),
            alreadyPaidOop = Cents(0),
        )
        assertEquals(30_000L, p.appliedToDeductible.value, "deductible portion")
        assertEquals(4_000L, p.coinsurance.value, "20% of the $200 remainder")
        assertEquals(34_000L, p.patientShare.value, "total share")
        assertTrue(!p.cappedAtOopMax, "not capped")

        // OOP cap binds
        val capped = projectCostShare(
            allowed = Cents(50_000),
            remainingDeductible = Cents(0),
            coinsuranceBasisPoints = 2_000,
            oopMax = Cents(10_000),
            alreadyPaidOop = Cents(9_500),
        )
        assertEquals(500L, capped.patientShare.value, "capped at remaining OOP")
        assertTrue(capped.cappedAtOopMax, "capped flag")

        assertThrowsIllegalArgument("negative allowed") {
            projectCostShare(Cents(-1), Cents(0), 2_000, Cents(100), Cents(0))
        }
        assertThrowsIllegalArgument("coinsurance range") {
            projectCostShare(Cents(100), Cents(0), 20_000, Cents(100), Cents(0))
        }
    }

    fun testOutlierConsensusRejectsSingleMethodAndPoisonedBaseline() {
        val values = listOf(100L, 102L, 98L, 101L, 99L, 103L, 97L, 100L, 1_000_000L)
        val report = evaluateOutliers(values)
        assertEquals(9, report.count, "count")
        val big = report.flags.first { it.value == 1_000_000L }
        assertTrue(big.confirmed, "huge outlier confirmed by consensus: ${big.methods}")
        // A single huge value stretches mean/stddev so far that the Z-score misses it;
        // MAD and IQR still catch it. This is why only consensus may confirm an anomaly.
        assertTrue(OutlierMethod.MAD in big.methods, "MAD flags it: ${big.methods}")
        assertTrue(OutlierMethod.IQR in big.methods, "IQR flags it: ${big.methods}")
        assertTrue(OutlierMethod.Z_SCORE !in big.methods, "Z-score alone is defeated by baseline stretching")

        // a value only one method would catch is never confirmed
        assertTrue(report.flags.none { !it.confirmed }, "no single-method flag is confirmed")

        // a degenerate baseline (all values equal) has zero spread: the report must
        // say MAD is unavailable instead of dividing by zero or inventing a flag
        val flat = listOf(100L, 100L, 100L, 100L, 100L, 100L, 100L, 100L, 100L, 999_999L)
        val flatReport = evaluateOutliers(flat)
        assertTrue(!flatReport.madAvailable, "zero MAD reported unavailable")
        assertTrue(flatReport.flags.isEmpty(), "no method can flag on a zero-spread baseline (honest gap, not a false positive)")

        assertThrowsIllegalArgument("fewer than 8 values") { evaluateOutliers(listOf(1L, 2L, 3L)) }
    }

    fun testDedupeFingerprintsAreCanonicalAndPrivate() {
        val a = IngestRecord("POL-ABC", "2026-05-01", "Lancaster General Hospital", Cents(12_500))
        val b = IngestRecord("POL-ABC", "2026-05-01", "  lancaster   GENERAL hospital ", Cents(12_500))
        val c = IngestRecord("POL-ABC", "2026-05-01", "Lancaster General Hospital", Cents(12_501))
        assertEquals(recordFingerprint(a), recordFingerprint(b), "whitespace/case variants hash the same")
        assertTrue(recordFingerprint(a) != recordFingerprint(c), "a different amount hashes differently")
        assertEquals(64, recordFingerprint(a).length, "sha-256 hex length")
        assertTrue(!recordFingerprint(a).contains("POL-ABC"), "policy token is not echoed in the hash")

        val groups = duplicateGroups(listOf(a, b, c))
        assertEquals(1, groups.size, "one duplicate group")
        assertEquals(listOf(0, 1), groups.first().indices, "first two records grouped")
        assertThrowsIllegalArgument("blank policy token") {
            recordFingerprint(IngestRecord(" ", "2026-05-01", "X", Cents(1)))
        }
    }

    fun testGfeVarianceThresholds() {
        assertEquals(GfeStatus.PPDR_ELIGIBLE_OVER_400, gfeVarianceStatus(Cents(120_000), Cents(160_000)), "exactly \$400 is eligible")
        assertEquals(GfeStatus.VARIANCE_UNDER_400, gfeVarianceStatus(Cents(120_000), Cents(159_999)), "\$399.99 is under")
        assertEquals(GfeStatus.AT_OR_BELOW_GFE, gfeVarianceStatus(Cents(120_000), Cents(90_000)), "below GFE")
        assertEquals(GfeStatus.AT_OR_BELOW_GFE, gfeVarianceStatus(Cents(120_000), Cents(120_000)), "equal to GFE")
        assertThrowsIllegalArgument("negative GFE") { gfeVarianceStatus(Cents(-1), Cents(0)) }
    }

    fun testStatuteApplicabilityIsNeverOverconfident() {
        val statute = StatuteWindow(
            id = "PA-ACT-52",
            start = LocalDate.of(2025, 6, 13),
            end = LocalDate.of(2035, 12, 31),
            applicable = setOf(PlanRegulatoryType.COMMERCIAL_FULLY_INSURED, PlanRegulatoryType.PENNIE),
            excluded = setOf(PlanRegulatoryType.ERISA_SELF_FUNDED, PlanRegulatoryType.MEDICARE, PlanRegulatoryType.MEDICAID),
        )
        val inWindow = LocalDate.of(2026, 6, 1)
        assertTrue(
            evaluateStatute(statute, PlanRegulatoryType.COMMERCIAL_FULLY_INSURED, inWindow) is Applicability.Applicable,
            "commercial plan in window is applicable",
        )
        assertTrue(
            evaluateStatute(statute, PlanRegulatoryType.ERISA_SELF_FUNDED, inWindow) is Applicability.Inapplicable,
            "ERISA plan is inapplicable",
        )
        assertTrue(
            evaluateStatute(statute, PlanRegulatoryType.UNKNOWN, inWindow) is Applicability.Inconclusive,
            "unknown plan type is inconclusive, never applicable",
        )
        assertTrue(
            evaluateStatute(statute, PlanRegulatoryType.COMMERCIAL_FULLY_INSURED, null) is Applicability.Inconclusive,
            "missing service date is inconclusive",
        )
        assertTrue(
            evaluateStatute(statute, PlanRegulatoryType.COMMERCIAL_FULLY_INSURED, LocalDate.of(2024, 1, 1)) is Applicability.Inapplicable,
            "outside window is inapplicable",
        )
    }

    fun runAll(): Int {
        val tests = listOf(
            ::testMoneyIsExactCents,
            ::testRateDeltaRounding,
            ::testCostShareProjection,
            ::testOutlierConsensusRejectsSingleMethodAndPoisonedBaseline,
            ::testDedupeFingerprintsAreCanonicalAndPrivate,
            ::testGfeVarianceThresholds,
            ::testStatuteApplicabilityIsNeverOverconfident,
        )
        tests.forEach { it.invoke() }
        return tests.size
    }
}

fun main() {
    val count = AuditCoreMathTestSuite.runAll()
    println("OK: $count audit core test groups passed.")
}
