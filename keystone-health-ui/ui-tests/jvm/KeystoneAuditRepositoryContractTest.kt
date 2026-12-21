package com.keystone.health.ui.audit

// JVM contract tests for the KeystoneAuditRepository seam. The same assertions
// run against every implementation that needs no Android runtime; SQLite and
// Chaquopy backends are exercised through their error mapping.

import java.io.FileNotFoundException
import java.io.IOException
import java.math.BigDecimal
import java.security.SignatureException
import java.time.LocalDate
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class KeystoneAuditRepositoryContractTest {

    private val today: LocalDate = LocalDate.of(2026, 12, 21)

    private val request = AuditRunRequest(
        claimId = "CLM-PA-0001",
        ratingArea = "RA2",
        serviceDate = today,
        billedCents = 32500,
        allowedCents = 17400,
        responsibilityCents = 13050
    )

    private fun repositories(): List<KeystoneAuditRepository> = listOf(
        PlaceholderAuditRepository(),
        InMemoryAuditRepository()
    )

    private fun <T> assertOk(result: AuditRepositoryResult<T>): T = when (result) {
        is AuditRepositoryResult.Ok -> result.value
        is AuditRepositoryResult.Err -> throw AssertionError("expected Ok, got $result")
    }

    private fun <T> assertErr(result: AuditRepositoryResult<T>): AuditRepositoryResult.Err =
        when (result) {
            is AuditRepositoryResult.Err -> result
            is AuditRepositoryResult.Ok -> throw AssertionError("expected Err, got $result")
        }

    private class PyException(message: String) : RuntimeException(message)

    private class SQLiteException(message: String) : RuntimeException(message)

    @Test
    fun everyImplementationReturnsNonEmptyInvariantPreservingSnapshots() {
        runBlocking {
            repositories().forEach { repository ->
                val snapshot = assertOk(repository.loadSnapshot())
                assertTrue(snapshot.claims.isNotEmpty())
                assertTrue(snapshot.rateFilings.isNotEmpty())
                assertTrue(snapshot.integritySummary.isNotBlank())
                snapshot.claims.forEach { claim ->
                    assertEquals(claim.totalBilledCents, claim.lineItems.sumOf { it.billedCents })
                    assertEquals(claim.totalAllowedCents, claim.lineItems.sumOf { it.allowedCents })
                    assertTrue(claim.totalAllowedCents <= claim.totalBilledCents)
                    assertTrue(claim.patientResponsibilityCents <= claim.totalAllowedCents)
                    assertTrue(claim.ratingArea.matches(Regex("^RA[1-9]$")))
                }
            }
            assertEquals(
                DataSourceKind.PLACEHOLDER,
                assertOk(PlaceholderAuditRepository().loadSnapshot()).provenance.sourceKind
            )
            assertEquals(
                DataSourceKind.SQLITE_LOCAL,
                assertOk(InMemoryAuditRepository().loadSnapshot()).provenance.sourceKind
            )
        }
    }

    @Test
    fun ratingAreaAndDecimalThresholdFilteringIsExact() {
        runBlocking {
            repositories().forEach { repository ->
                val ra1 = assertOk(repository.queryRateFilings(ratingArea = "RA1"))
                assertTrue(ra1.isNotEmpty())
                assertTrue(ra1.all { it.ratingArea == "RA1" })

                val threshold = BigDecimal("15.97")
                val filtered = assertOk(repository.queryRateFilings(minApprovedPct = threshold))
                assertTrue(filtered.all { it.approvedIncreasePct >= threshold })
                assertTrue(filtered.any { it.approvedIncreasePct.compareTo(threshold) == 0 })

                val gold = assertOk(repository.queryRateFilings(metalTier = "Gold"))
                assertTrue(gold.isNotEmpty())
                assertTrue(gold.all { it.metalTier == MetalTier.GOLD })
            }
        }
    }

    @Test
    fun errorMappingIsTypedAndNeverLeaksRawExceptions() {
        assertEquals(
            AuditErrorCode.PYTHON_BRIDGE_FAILURE,
            AuditErrorMapper.map(PyException("bridge down")).code
        )
        assertEquals(
            AuditErrorCode.CRYPTO_VERIFY_FAILED,
            AuditErrorMapper.map(SignatureException("bad signature")).code
        )
        assertEquals(
            AuditErrorCode.SCHEMA_MISMATCH,
            AuditErrorMapper.map(SQLiteException("file is not a database")).code
        )
        assertEquals(
            AuditErrorCode.MISSING_SOURCE_MODULE,
            AuditErrorMapper.map(FileNotFoundException("missing.py")).code
        )
        assertEquals(
            AuditErrorCode.INVALID_LEDGER_INVARIANT,
            AuditErrorMapper.map(IllegalArgumentException("allowed > billed")).code
        )
        val io = AuditErrorMapper.map(IOException("db closed"))
        assertEquals(AuditErrorCode.DB_UNAVAILABLE, io.code)
        assertTrue(io.retryable)
    }

    @Test
    fun chaquopyBackedRepositoryMapsBridgeFailures() {
        val failingBridge = object : ChaquopyAuditBridge {
            override suspend fun runAudit(request: AuditRunRequest): ClaimAuditRecord =
                throw PyException("bridge down")

            override suspend fun verifyBundleDigest(expectedSha256Hex: String): Boolean =
                throw IOException("ledger closed")
        }

        runBlocking {
            val repository = ChaquopyBackedRepository(failingBridge)
            assertEquals(
                AuditErrorCode.PYTHON_BRIDGE_FAILURE,
                assertErr(repository.runAudit(request)).code
            )
            val verify = assertErr(repository.verifyBundleDigest("a".repeat(64)))
            assertEquals(AuditErrorCode.DB_UNAVAILABLE, verify.code)
            assertTrue(verify.retryable)
            assertEquals(
                AuditErrorCode.MISSING_SOURCE_MODULE,
                assertErr(repository.loadSnapshot()).code
            )
        }
    }

    @Test
    fun reAuditIsIdempotent() {
        runBlocking {
            val repository = InMemoryAuditRepository()
            val sizeBefore = repository.ledgerSize()
            val first = assertOk(repository.runAudit(request))
            val second = assertOk(repository.runAudit(request))
            assertEquals(first, second)
            assertEquals(sizeBefore, repository.ledgerSize())
            assertEquals(2, repository.runCount(request.claimId))
        }
    }

    @Test
    fun bundleDigestValidationIsTyped() {
        runBlocking {
            assertEquals(
                AuditErrorCode.CRYPTO_VERIFY_FAILED,
                assertErr(PlaceholderAuditRepository().verifyBundleDigest("not-hex")).code
            )
            assertEquals(
                AuditErrorCode.MISSING_SOURCE_MODULE,
                assertErr(PlaceholderAuditRepository().verifyBundleDigest("a".repeat(64))).code
            )
            assertEquals(true, assertOk(InMemoryAuditRepository().verifyBundleDigest("a".repeat(64))))
            assertEquals(false, assertOk(InMemoryAuditRepository().verifyBundleDigest("nope")))
        }
    }

    @Test
    fun invalidRequestsAreRejectedAtConstruction() {
        try {
            AuditRunRequest("CLM-X", "RA10", today, 100, 50, 10)
            throw AssertionError("expected IllegalArgumentException for RA10")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
        try {
            AuditRunRequest("CLM-X", "RA1", today, 100, 150, 10)
            throw AssertionError("expected IllegalArgumentException for allowed > billed")
        } catch (expected: IllegalArgumentException) {
            // expected
        }
    }
}
