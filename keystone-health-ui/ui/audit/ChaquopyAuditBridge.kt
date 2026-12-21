package com.keystone.health.ui.audit

// Chaquopy isolation: the only place that may talk to com.chaquo.python lives
// behind ChaquopyAuditBridge, so JVM tests can fake it without Android runtime
// stubs. Exceptions are mapped to AuditErrorCode here, never leaked as raw
// PyException into Compose.

import java.io.FileNotFoundException
import java.io.IOException
import java.security.SignatureException
import kotlinx.coroutines.CancellationException

interface ChaquopyAuditBridge {
    suspend fun runAudit(request: AuditRunRequest): ClaimAuditRecord

    suspend fun verifyBundleDigest(expectedSha256Hex: String): Boolean
}

object AuditErrorMapper {

    /**
     * Maps a bridge/storage failure to a typed error. Matching is by class name
     * for Chaquopy and Android SQLite types so this file stays free of those
     * dependencies and can be tested on the JVM.
     */
    fun map(throwable: Throwable): AuditRepositoryResult.Err {
        val typeName = throwable::class.java.name
        val message = throwable.message ?: typeName
        return when {
            typeName.endsWith("PyException") ->
                AuditRepositoryResult.Err(AuditErrorCode.PYTHON_BRIDGE_FAILURE, message)

            throwable is SignatureException ->
                AuditRepositoryResult.Err(AuditErrorCode.CRYPTO_VERIFY_FAILED, message)

            throwable is FileNotFoundException ->
                AuditRepositoryResult.Err(AuditErrorCode.MISSING_SOURCE_MODULE, message)

            typeName.contains("SQLiteException") ->
                AuditRepositoryResult.Err(AuditErrorCode.SCHEMA_MISMATCH, message)

            throwable is IllegalArgumentException ->
                AuditRepositoryResult.Err(AuditErrorCode.INVALID_LEDGER_INVARIANT, message)

            throwable is IOException ->
                AuditRepositoryResult.Err(AuditErrorCode.DB_UNAVAILABLE, message, retryable = true)

            else ->
                AuditRepositoryResult.Err(AuditErrorCode.DB_UNAVAILABLE, message, retryable = true)
        }
    }
}

class ChaquopyBackedRepository(
    private val bridge: ChaquopyAuditBridge
) : KeystoneAuditRepository {

    override suspend fun loadSnapshot(): AuditRepositoryResult<AuditSnapshot> =
        AuditRepositoryResult.Err(
            AuditErrorCode.MISSING_SOURCE_MODULE,
            "The snapshot bridge is not wired yet"
        )

    override suspend fun runAudit(request: AuditRunRequest): AuditRepositoryResult<ClaimAuditRecord> =
        try {
            AuditRepositoryResult.Ok(bridge.runAudit(request))
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (failure: Throwable) {
            AuditErrorMapper.map(failure)
        }

    override suspend fun queryRateFilings(
        ratingArea: String?,
        metalTier: String?,
        minApprovedPct: java.math.BigDecimal?
    ): AuditRepositoryResult<List<PaRateFiling>> =
        AuditRepositoryResult.Err(
            AuditErrorCode.MISSING_SOURCE_MODULE,
            "The rate-filing bridge is not wired yet"
        )

    override suspend fun verifyBundleDigest(
        expectedSha256Hex: String
    ): AuditRepositoryResult<Boolean> =
        try {
            AuditRepositoryResult.Ok(bridge.verifyBundleDigest(expectedSha256Hex))
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (failure: Throwable) {
            AuditErrorMapper.map(failure)
        }
}
