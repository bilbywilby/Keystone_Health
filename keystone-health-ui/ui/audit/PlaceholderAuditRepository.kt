package com.keystone.health.ui.audit

// Two KeystoneAuditRepository implementations that need no Android runtime:
// the placeholder source used by the app today, and an in-memory fake that
// behaves like a local ledger for contract tests.

import java.math.BigDecimal

class PlaceholderAuditRepository(
    private val claims: List<ClaimAuditRecord> = KeystonePlaceholderData.claims,
    private val rateFilings: List<PaRateFiling> = KeystonePlaceholderData.rateFilings
) : KeystoneAuditRepository {

    private val provenance = ProvenanceMeta(
        sourceKind = DataSourceKind.PLACEHOLDER,
        generatorId = "keystone-placeholder",
        schemaVersion = "1.0",
        verifiedAtUtc = null,
        manifestDigest = null
    )

    override suspend fun loadSnapshot(): AuditRepositoryResult<AuditSnapshot> =
        AuditRepositoryResult.Ok(
            AuditSnapshot(
                claims = claims,
                rateFilings = rateFilings,
                integritySummary = KeystonePlaceholderData.integritySummary.lastVerifiedTimestamp,
                provenance = provenance
            )
        )

    override suspend fun runAudit(request: AuditRunRequest): AuditRepositoryResult<ClaimAuditRecord> {
        val claim = claims.firstOrNull { it.claimId == request.claimId }
            ?: return AuditRepositoryResult.Err(
                AuditErrorCode.MISSING_SOURCE_MODULE,
                "No placeholder claim for ${request.claimId}"
            )
        return if (claim.totalAllowedCents <= claim.totalBilledCents) {
            AuditRepositoryResult.Ok(claim)
        } else {
            AuditRepositoryResult.Err(
                AuditErrorCode.INVALID_LEDGER_INVARIANT,
                "allowed exceeds billed for ${claim.claimId}"
            )
        }
    }

    override suspend fun queryRateFilings(
        ratingArea: String?,
        metalTier: String?,
        minApprovedPct: BigDecimal?
    ): AuditRepositoryResult<List<PaRateFiling>> =
        AuditRepositoryResult.Ok(
            filterRateFilings(rateFilings, ratingArea, metalTier, minApprovedPct)
        )

    override suspend fun verifyBundleDigest(
        expectedSha256Hex: String
    ): AuditRepositoryResult<Boolean> {
        if (!expectedSha256Hex.matches(Regex("^[0-9a-f]{64}$"))) {
            return AuditRepositoryResult.Err(
                AuditErrorCode.CRYPTO_VERIFY_FAILED,
                "Malformed SHA-256 hex digest"
            )
        }
        return AuditRepositoryResult.Err(
            AuditErrorCode.MISSING_SOURCE_MODULE,
            "Placeholder mode has no signed bundle to verify"
        )
    }
}

class InMemoryAuditRepository(
    claims: List<ClaimAuditRecord> = KeystonePlaceholderData.claims,
    private val rateFilings: List<PaRateFiling> = KeystonePlaceholderData.rateFilings
) : KeystoneAuditRepository {

    private val ledger = LinkedHashMap<String, ClaimAuditRecord>()
    private val runCounts = mutableMapOf<String, Int>()

    init {
        claims.forEach { ledger[it.claimId] = it }
    }

    private val provenance = ProvenanceMeta(
        sourceKind = DataSourceKind.SQLITE_LOCAL,
        generatorId = "in-memory-contract-fake",
        schemaVersion = "1.0"
    )

    override suspend fun loadSnapshot(): AuditRepositoryResult<AuditSnapshot> =
        AuditRepositoryResult.Ok(
            AuditSnapshot(
                claims = ledger.values.toList(),
                rateFilings = rateFilings,
                integritySummary = "In-memory ledger (${ledger.size} claims)",
                provenance = provenance
            )
        )

    override suspend fun runAudit(request: AuditRunRequest): AuditRepositoryResult<ClaimAuditRecord> {
        val existing = ledger[request.claimId]
            ?: return AuditRepositoryResult.Err(
                AuditErrorCode.MISSING_SOURCE_MODULE,
                "No ledger entry for ${request.claimId}"
            )
        if (existing.totalAllowedCents > existing.totalBilledCents) {
            return AuditRepositoryResult.Err(
                AuditErrorCode.INVALID_LEDGER_INVARIANT,
                "allowed exceeds billed for ${existing.claimId}"
            )
        }
        // Re-running is idempotent: the entry is replaced, never duplicated.
        runCounts[request.claimId] = (runCounts[request.claimId] ?: 0) + 1
        ledger[request.claimId] = existing
        return AuditRepositoryResult.Ok(existing)
    }

    override suspend fun queryRateFilings(
        ratingArea: String?,
        metalTier: String?,
        minApprovedPct: BigDecimal?
    ): AuditRepositoryResult<List<PaRateFiling>> =
        AuditRepositoryResult.Ok(
            filterRateFilings(rateFilings, ratingArea, metalTier, minApprovedPct)
        )

    override suspend fun verifyBundleDigest(
        expectedSha256Hex: String
    ): AuditRepositoryResult<Boolean> =
        AuditRepositoryResult.Ok(
            expectedSha256Hex.matches(Regex("^[0-9a-f]{64}$"))
        )

    fun runCount(claimId: String): Int = runCounts[claimId] ?: 0

    fun ledgerSize(): Int = ledger.size
}
