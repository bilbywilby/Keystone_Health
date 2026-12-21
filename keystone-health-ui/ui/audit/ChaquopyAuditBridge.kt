package com.keystone.health.ui.audit

// Chaquopy isolation: the only place that may talk to com.chaquo.python lives
// behind PythonAuditBridge, so JVM tests can supply deterministic fakes without
// Android runtime stubs. Exceptions are mapped to AuditErrorCode here, never
// leaked as raw PyException into Compose.
//
// Adapted to the repo models: ClaimAuditRecord uses total*Cents fields and an
// AuditStatus enum, PaRateFiling uses approvedIncreasePct and MetalTier.

import java.math.BigDecimal
import java.time.Instant
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/**
 * Pure-Kotlin bridge seam decoupling [ChaquopyAuditBridge] from Android /
 * Chaquopy runtime types so JVM unit tests can supply deterministic fakes.
 */
interface PythonAuditBridge {
    fun isRuntimeAvailable(): Boolean

    fun invokeJson(module: String, function: String, payloadJson: String): String
}

/**
 * Storage abstraction so JVM tests can back [ChaquopyAuditBridge] with an
 * in-memory fake or a real SQLite/JDBC implementation.
 */
interface SqliteAuditStore {
    fun readSnapshot(): AuditRepositoryResult<AuditSnapshot>

    fun upsertClaim(record: ClaimAuditRecord)

    fun queryRateFilings(
        ratingArea: String?,
        metalTier: String?,
        minApprovedPct: BigDecimal?
    ): AuditRepositoryResult<List<PaRateFiling>>

    fun currentManifestDigest(): String?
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

            throwable is java.security.SignatureException ->
                AuditRepositoryResult.Err(AuditErrorCode.CRYPTO_VERIFY_FAILED, message)

            // The bridge raises IllegalStateException for signature/integrity
            // failures; a false verification is never overridden.
            throwable is IllegalStateException ->
                AuditRepositoryResult.Err(AuditErrorCode.CRYPTO_VERIFY_FAILED, message)

            throwable is java.io.FileNotFoundException ->
                AuditRepositoryResult.Err(AuditErrorCode.MISSING_SOURCE_MODULE, message)

            typeName.contains("SQLiteException") ->
                AuditRepositoryResult.Err(AuditErrorCode.SCHEMA_MISMATCH, message)

            throwable is IllegalArgumentException ->
                AuditRepositoryResult.Err(AuditErrorCode.INVALID_LEDGER_INVARIANT, message)

            throwable is java.io.IOException ->
                AuditRepositoryResult.Err(AuditErrorCode.DB_UNAVAILABLE, message, retryable = true)

            else ->
                AuditRepositoryResult.Err(AuditErrorCode.DB_UNAVAILABLE, message, retryable = true)
        }
    }
}

/**
 * Production adapter executing v2 Python audit modules over [PythonAuditBridge],
 * backed by a local SQLite reader for snapshot and filing queries.
 */
class ChaquopyAuditBridge(
    private val pythonBridge: PythonAuditBridge,
    private val sqliteStore: SqliteAuditStore,
    private val moduleName: String = "src.audit_engine",
    private val schemaVersion: String = "v2",
    private val clockNow: () -> Instant = { Instant.now() }
) : KeystoneAuditRepository {

    override suspend fun loadSnapshot(): AuditRepositoryResult<AuditSnapshot> =
        withContext(Dispatchers.IO) {
            if (!pythonBridge.isRuntimeAvailable()) {
                return@withContext AuditRepositoryResult.Err(
                    code = AuditErrorCode.PYTHON_BRIDGE_FAILURE,
                    message = "Chaquopy Python runtime is not initialized",
                    retryable = true
                )
            }
            when (val dbResult = sqliteStore.readSnapshot()) {
                is AuditRepositoryResult.Err -> dbResult
                is AuditRepositoryResult.Ok -> {
                    val snapshot = dbResult.value
                    AuditRepositoryResult.Ok(
                        snapshot.copy(
                            provenance = ProvenanceMeta(
                                sourceKind = DataSourceKind.CHAQUOPY_AUDIT_V2,
                                generatorId = "$moduleName:chaquopy",
                                schemaVersion = schemaVersion,
                                verifiedAtUtc = clockNow(),
                                manifestDigest = snapshot.provenance.manifestDigest
                            )
                        )
                    )
                }
            }
        }

    override suspend fun runAudit(
        request: AuditRunRequest
    ): AuditRepositoryResult<ClaimAuditRecord> = withContext(Dispatchers.IO) {
        if (!pythonBridge.isRuntimeAvailable()) {
            return@withContext AuditRepositoryResult.Err(
                code = AuditErrorCode.PYTHON_BRIDGE_FAILURE,
                message = "Chaquopy Python runtime is not initialized",
                retryable = true
            )
        }

        val rawResponse = try {
            pythonBridge.invokeJson(
                module = moduleName,
                function = "audit_claim_json",
                payloadJson = buildRequestJson(request)
            )
        } catch (failure: Throwable) {
            if (failure is kotlinx.coroutines.CancellationException) throw failure
            return@withContext AuditErrorMapper.map(failure)
        }

        val parsed = parseAuditWireJson(rawResponse)
            ?: return@withContext AuditRepositoryResult.Err(
                code = AuditErrorCode.SCHEMA_MISMATCH,
                message = "Malformed v2 audit_claim_json response",
                retryable = false
            )

        if (!parsed.invariantsValid()) {
            return@withContext AuditRepositoryResult.Err(
                code = AuditErrorCode.INVALID_LEDGER_INVARIANT,
                message = "Claim totals or cost-share invariants violated",
                retryable = false
            )
        }

        val record = parsed.toRecord(request)
        sqliteStore.upsertClaim(record)
        AuditRepositoryResult.Ok(record)
    }

    override suspend fun queryRateFilings(
        ratingArea: String?,
        metalTier: String?,
        minApprovedPct: BigDecimal?
    ): AuditRepositoryResult<List<PaRateFiling>> = withContext(Dispatchers.IO) {
        sqliteStore.queryRateFilings(ratingArea, metalTier, minApprovedPct)
    }

    override suspend fun verifyBundleDigest(
        expectedSha256Hex: String
    ): AuditRepositoryResult<Boolean> = withContext(Dispatchers.IO) {
        val normalized = expectedSha256Hex.trim().lowercase()
        if (!normalized.matches(Regex("^[0-9a-f]{64}$"))) {
            return@withContext AuditRepositoryResult.Err(
                code = AuditErrorCode.CRYPTO_VERIFY_FAILED,
                message = "Invalid SHA-256 hex digest format",
                retryable = false
            )
        }
        val actual = sqliteStore.currentManifestDigest()?.trim()?.lowercase()
            ?: return@withContext AuditRepositoryResult.Err(
                code = AuditErrorCode.DB_UNAVAILABLE,
                message = "No manifest digest recorded in SQLite store",
                retryable = true
            )
        AuditRepositoryResult.Ok(actual == normalized)
    }

    private fun buildRequestJson(request: AuditRunRequest): String {
        fun esc(value: String) = value
            .replace("\\", "\\\\")
            .replace("\"", "\\\"")
            .replace("\n", "\\n")
            .replace("\r", "\\r")
        return """{"schema_version":"${esc(schemaVersion)}","engine":"${esc(request.expectedEngineVersion)}","claim_id":"${esc(request.claimId)}","rating_area":"${esc(request.ratingArea)}","service_date":"${request.serviceDate}","billed_cents":${request.billedCents},"allowed_cents":${request.allowedCents},"responsibility_cents":${request.responsibilityCents}}"""
    }

    /**
     * Minimal deterministic parser for the wire contract fields; swap in
     * kotlinx.serialization or Moshi if the project adds a JSON dependency.
     */
    private fun parseAuditWireJson(raw: String): ParsedAuditWire? {
        val claimId = Regex("\"claim_id\"\\s*:\\s*\"([^\"]+)\"").find(raw)
            ?.groupValues?.get(1) ?: return null
        val billed = Regex("\"billed_cents\"\\s*:\\s*(-?\\d+)").find(raw)
            ?.groupValues?.get(1)?.toLongOrNull() ?: return null
        val allowed = Regex("\"allowed_cents\"\\s*:\\s*(-?\\d+)").find(raw)
            ?.groupValues?.get(1)?.toLongOrNull() ?: return null
        val responsibility = Regex("\"responsibility_cents\"\\s*:\\s*(-?\\d+)").find(raw)
            ?.groupValues?.get(1)?.toLongOrNull() ?: return null
        val status = Regex("\"status\"\\s*:\\s*\"([^\"]+)\"").find(raw)?.groupValues?.get(1)
        return ParsedAuditWire(claimId, billed, allowed, responsibility, status)
    }
}

private data class ParsedAuditWire(
    val claimId: String,
    val billedCents: Long,
    val allowedCents: Long,
    val responsibilityCents: Long,
    val statusRaw: String?
) {
    fun invariantsValid(): Boolean =
        billedCents >= 0 &&
            allowedCents in 0..billedCents &&
            responsibilityCents in 0..allowedCents

    fun toRecord(request: AuditRunRequest): ClaimAuditRecord = ClaimAuditRecord(
        claimId = claimId,
        providerName = "Python audit engine",
        carrierName = "v2 audit response",
        ratingArea = request.ratingArea,
        serviceDate = request.serviceDate.toString(),
        appealDeadline = "",
        status = parseAuditStatus(statusRaw),
        totalBilledCents = billedCents,
        totalAllowedCents = allowedCents,
        patientResponsibilityCents = responsibilityCents,
        statuteCitations = emptyList(),
        lineItems = emptyList()
    )
}

/** Maps the Python wire status onto the UI enum; unknown values stay neutral. */
fun parseAuditStatus(raw: String?): AuditStatus = when (raw?.trim()?.uppercase()) {
    "FLAGGED", "VIOLATION", "FLAGGED_OVERCHARGE" -> AuditStatus.FLAGGED_OVERCHARGE
    "APPEAL", "APPEAL_WINDOW_OPEN" -> AuditStatus.APPEAL_WINDOW_OPEN
    "NEEDS_EOB" -> AuditStatus.NEEDS_EOB
    else -> AuditStatus.VERIFIED
}
