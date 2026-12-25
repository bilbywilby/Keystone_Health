package com.keystone.health.ui.audit

// Repository seam between the Compose UI and whatever stores the data
// (placeholder snapshots today, SQLite + Chaquopy later). The UI only ever
// receives immutable snapshots and typed results - no SQLite, Python or
// Chaquopy handles cross this boundary.
//
// Money stays in integer cents (Long) or exact BigDecimal percentages; no
// Double/Float appears in any field.

import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDate

enum class DataSourceKind {
    PLACEHOLDER,
    SQLITE_LOCAL,
    CHAQUOPY_AUDIT_V2
}

data class ProvenanceMeta(
    val sourceKind: DataSourceKind,
    val generatorId: String,
    val schemaVersion: String,
    val verifiedAtUtc: Instant? = null,
    val manifestDigest: String? = null
) {
    init {
        require(generatorId.isNotBlank()) { "generatorId must not be blank" }
        require(schemaVersion.isNotBlank()) { "schemaVersion must not be blank" }
        require(manifestDigest == null || manifestDigest.matches(Regex("^[0-9a-f]{64}$"))) {
            "manifestDigest must be lowercase SHA-256 hex"
        }
    }
}

data class AuditSnapshot(
    val claims: List<ClaimAuditRecord>,
    val rateFilings: List<PaRateFiling>,
    val integritySummary: String,
    val provenance: ProvenanceMeta
)

data class AuditRunRequest(
    val claimId: String,
    val ratingArea: String,
    val serviceDate: LocalDate,
    val billedCents: Long,
    val allowedCents: Long,
    val responsibilityCents: Long,
    val expectedEngineVersion: String = "v2"
) {
    init {
        require(claimId.isNotBlank()) { "claimId must not be blank" }
        require(ratingArea.matches(Regex("^RA[1-9]$"))) { "ratingArea must be RA1..RA9" }
        require(billedCents >= 0 && allowedCents >= 0 && responsibilityCents >= 0) {
            "amounts must be non-negative cents"
        }
        require(allowedCents <= billedCents) { "allowed must not exceed billed" }
        require(responsibilityCents <= allowedCents) { "responsibility must not exceed allowed" }
        require(expectedEngineVersion.isNotBlank()) { "expectedEngineVersion must not be blank" }
    }
}

sealed interface AuditRepositoryResult<out T> {
    data class Ok<T>(val value: T) : AuditRepositoryResult<T>
    data class Err(
        val code: AuditErrorCode,
        val message: String,
        val retryable: Boolean = false
    ) : AuditRepositoryResult<Nothing>
}

enum class AuditErrorCode {
    DB_UNAVAILABLE,
    SCHEMA_MISMATCH,
    PYTHON_BRIDGE_FAILURE,
    CRYPTO_VERIFY_FAILED,
    INVALID_LEDGER_INVARIANT,
    MISSING_SOURCE_MODULE
}

interface KeystoneAuditRepository {
    suspend fun loadSnapshot(): AuditRepositoryResult<AuditSnapshot>

    suspend fun runAudit(request: AuditRunRequest): AuditRepositoryResult<ClaimAuditRecord>

    suspend fun queryRateFilings(
        ratingArea: String? = null,
        metalTier: String? = null,
        minApprovedPct: BigDecimal? = null
    ): AuditRepositoryResult<List<PaRateFiling>>

    suspend fun verifyBundleDigest(expectedSha256Hex: String): AuditRepositoryResult<Boolean>
}

/** Shared filtering so every implementation applies the same exact-decimal rules. */
internal fun filterRateFilings(
    filings: List<PaRateFiling>,
    ratingArea: String?,
    metalTier: String?,
    minApprovedPct: BigDecimal?
): List<PaRateFiling> {
    val areas = ratingArea?.let { listOf(it) } ?: (1..9).map { "RA$it" }
    return PaRateFilings.forRatingAreas(filings, areas)
        .filter { metalTier == null || it.metalTier.label.equals(metalTier, ignoreCase = true) }
        .filter { minApprovedPct == null || it.approvedIncreasePct >= minApprovedPct }
}
