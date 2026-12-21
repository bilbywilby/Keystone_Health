package com.keystone.health.ui.v13

// JVM unit tests for the Integrity & FOSS sheet models.
// Pure Kotlin/JDK - no Android, no network.

import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Test

class IntegrityFossModelsTest {

    private val dataset = "2026-11-15"

    @Test
    fun freshnessUsesTheDatasetAgeAsOfTheChosenDate() {
        assertEquals(IntegrityStatus.VERIFIED, freshnessStatus(dataset, dataset))
        assertEquals(IntegrityStatus.VERIFIED, freshnessStatus("2027-05-14", dataset)) // 180 days
        assertEquals(IntegrityStatus.STALE, freshnessStatus("2027-05-15", dataset))    // 181 days
        assertEquals(IntegrityStatus.UNKNOWN, freshnessStatus("2026-11-14", dataset))
        assertEquals(IntegrityStatus.UNKNOWN, freshnessStatus("not-a-date", dataset))
    }

    @Test
    fun manifestStatusMapsTheCheck() {
        assertEquals(IntegrityStatus.UNKNOWN, manifestStatus(null))
        assertEquals(
            IntegrityStatus.VERIFIED,
            manifestStatus(ManifestCheck("a".repeat(64), "a".repeat(64)))
        )
        assertEquals(
            IntegrityStatus.STALE,
            manifestStatus(ManifestCheck("a".repeat(64), "b".repeat(64)))
        )
    }

    @Test
    fun fossMetadataRequiresHttpsAndNames() {
        val valid = FossBuildMetadata(
            appName = "Keystone Health",
            versionName = "1.0.1",
            buildType = "debug",
            commitLabel = "dev-snapshot",
            licenseName = "MIT License",
            licenseUrl = "https://opensource.org/license/mit",
            repositoryUrl = "https://github.com/bilbywilby/Keystone_Health"
        )
        assertEquals("MIT License", valid.licenseName)

        try {
            FossBuildMetadata("", "1.0", "debug", "x", "MIT", "https://a.example", "https://b.example")
            fail("expected IllegalArgumentException for a blank app name")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            FossBuildMetadata("K", "1.0", "debug", "x", "MIT", "http://a.example", "https://b.example")
            fail("expected IllegalArgumentException for a non-https license URL")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun bundleDatesMustBeIso() {
        try {
            BundleVersionInfo("v", "15/11/2026", "2026-12-01", null)
            fail("expected IllegalArgumentException for a non-ISO dataset date")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        val info = BundleVersionInfo("v", "2026-11-15", "2026-12-01", "2026-12-21")
        assertEquals("2026-11-15", info.datasetDateIso)
    }

    @Test
    fun stateRejectsANonSha256Digest() {
        val sample = KeystoneV13Samples.integrityFossState
        try {
            IntegrityFossState(
                manifestStatus = sample.manifestStatus,
                manifestDigestHex = "abc",
                databaseStatus = sample.databaseStatus,
                databaseClaimCount = sample.databaseClaimCount,
                bundle = sample.bundle,
                foss = sample.foss
            )
            fail("expected IllegalArgumentException for a non-SHA-256 digest")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }

    @Test
    fun samplesAreCoherent() {
        val state = KeystoneV13Samples.integrityFossState
        assertEquals(IntegrityStatus.VERIFIED, state.manifestStatus)
        assertEquals(IntegrityStatus.VERIFIED, state.databaseStatus)
        assertEquals(64, state.manifestDigestHex.length)
        assertEquals("PA-PY2027-v2.1", state.bundle.rulePackVersion)
        assertEquals("MIT License", state.foss.licenseName)
    }
}
