package com.keystone.health.ui.v13

// JVM unit tests for add-ons #6 (estimator) and #10 (release verifier).
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class V13AddOnModelsTest {

    // ---- #6 Precision cost & variance estimator ----

    @Test
    fun estimatorAppliesDeductibleThenCoinsuranceInExactCents() {
        val result = estimateCost(
            EstimatorInput(
                cptCode = "99285",
                billedCents = 450000,
                allowedCents = 120000,
                coinsurancePct = 20,
                deductibleRemainingCents = 50000,
                units = 1
            )
        )
        assertEquals(120000L, result.allowedForUnitsCents)
        assertEquals(50000L, result.deductibleAppliedCents)
        assertEquals(70000L, result.postDeductibleCents)
        assertEquals(14000L, result.coinsuranceCents)
        assertEquals(64000L, result.estimatedPatientShareCents)
        assertEquals(330000L, result.fmvDeltaCents)
    }

    @Test
    fun estimatorMultipliesUnitsAndCapsDeductibleAtAllowed() {
        val result = estimateCost(
            EstimatorInput(
                cptCode = "99213",
                billedCents = 10000,
                allowedCents = 8000,
                coinsurancePct = 25,
                deductibleRemainingCents = 999999,
                units = 3
            )
        )
        assertEquals(24000L, result.allowedForUnitsCents)
        assertEquals(24000L, result.deductibleAppliedCents)
        assertEquals(0L, result.postDeductibleCents)
        assertEquals(0L, result.coinsuranceCents)
        assertEquals(24000L, result.estimatedPatientShareCents)
        assertTrue(result.flags.any { it.contains("Deductible remaining exceeds") })
    }

    @Test
    fun estimatorCoinsuranceRoundsHalfUp() {
        // 10% of 999 cents = 99.9 -> 100
        val result = estimateCost(
            EstimatorInput("X", billedCents = 2000, allowedCents = 999, coinsurancePct = 10, deductibleRemainingCents = 0)
        )
        assertEquals(100L, result.coinsuranceCents)
    }

    @Test
    fun estimatorFlagsAllowedAboveBilled() {
        val result = estimateCost(
            EstimatorInput("X", billedCents = 500, allowedCents = 800, coinsurancePct = 10, deductibleRemainingCents = 0)
        )
        assertTrue(result.flags.any { it.contains("Allowed exceeds billed") })
        assertEquals(-300L, result.fmvDeltaCents)
    }

    @Test
    fun estimatorRejectsInvalidInput() {
        try {
            EstimatorInput("X", billedCents = 100, allowedCents = 50, coinsurancePct = 101, deductibleRemainingCents = 0)
            fail("expected IllegalArgumentException for coinsurance > 100")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            EstimatorInput("X", billedCents = 100, allowedCents = 50, coinsurancePct = 10, deductibleRemainingCents = 0, units = 0)
            fail("expected IllegalArgumentException for units = 0")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun dollarTextParsesToExactCents() {
        assertEquals(120050L, parseDollarTextToCents("$1,200.50"))
        assertEquals(120000L, parseDollarTextToCents("1200"))
        assertEquals(120050L, parseDollarTextToCents(" 1200.5 "))
        assertNull(parseDollarTextToCents("12.345"))
        assertNull(parseDollarTextToCents("abc"))
        assertNull(parseDollarTextToCents(""))
        assertNull(parseDollarTextToCents("99999999999999999999"))
    }

    @Test
    fun sha256FingerprintMatchesKnownVectors() {
        assertEquals(
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            sha256Hex("abc")
        )
        assertEquals(
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            sha256Hex("")
        )
    }

    // ---- #10 Release & data-pack integrity verifier ----

    @Test
    fun digestVerificationNormalizesCaseAndWhitespace() {
        val actual = "a".repeat(64)
        assertTrue(verifyManifestDigest(" ${"A".repeat(64)}\n", actual).matches)
        assertFalse(verifyManifestDigest("b".repeat(64), actual).matches)
        assertFalse(verifyManifestDigest("not-hex", actual).matches)
        assertFalse(verifyManifestDigest("a".repeat(63), actual).matches)
    }

    @Test
    fun releasePackValidatesCommitAndDigest() {
        val pack = ReleasePackInfo(
            rulePackVersion = "PA-PY2027-v2.1",
            releaseTag = "v2.1.0",
            commitSha = "d130d22",
            manifestDigestHex = "a".repeat(64),
            signatureState = SignatureState.UNKNOWN,
            sourceLabel = "test"
        )
        assertEquals("a".repeat(64), pack.manifestDigestHex)

        try {
            ReleasePackInfo("v", "tag", "XYZ", "a".repeat(64), SignatureState.UNKNOWN, "test")
            fail("expected IllegalArgumentException for a non-hex commit")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            ReleasePackInfo("v", "tag", "d130d22", "xyz", SignatureState.UNKNOWN, "test")
            fail("expected IllegalArgumentException for a non-hex digest")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun sampleReleasePacksAreValidAndDistinct() {
        val packs = KeystoneV13Samples.releasePacks
        assertEquals(2, packs.size)
        assertTrue(packs[0].manifestDigestHex != packs[1].manifestDigestHex)
        assertEquals(SignatureState.VERIFIED, packs[0].signatureState)
    }
}
