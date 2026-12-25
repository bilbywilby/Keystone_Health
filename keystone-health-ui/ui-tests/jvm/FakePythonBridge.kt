package com.keystone.health.ui.audit

// JVM test double for the Chaquopy seam: implements PythonAuditBridge and
// SqliteAuditStore with deterministic failures, and exposes the real
// ChaquopyAuditBridge repository so tests exercise the production code path.

import java.math.BigDecimal

class FakePythonBridge(
    var runtimeAvailable: Boolean = true,
    var manifestDigest: String? = "0".repeat(64),
    var failWith: Throwable? = null,
    var customResponseJson: ((String) -> String)? = null,
    initialClaims: List<ClaimAuditRecord> = emptyList(),
    initialFilings: List<PaRateFiling> = emptyList()
) : PythonAuditBridge, SqliteAuditStore {

    val invocations = mutableListOf<Pair<String, String>>()

    private val claimsById = linkedMapOf<String, ClaimAuditRecord>().apply {
        initialClaims.forEach { put(it.claimId, it) }
    }
    private val filings = initialFilings.toMutableList()

    val repository: KeystoneAuditRepository by lazy { ChaquopyAuditBridge(this, this) }

    override fun isRuntimeAvailable(): Boolean = runtimeAvailable

    override fun invokeJson(module: String, function: String, payloadJson: String): String {
        invocations += "$module.$function" to payloadJson
        failWith?.let { throw it }
        customResponseJson?.let { return it(payloadJson) }

        val claimId = Regex("\"claim_id\"\\s*:\\s*\"([^\"]+)\"")
            .find(payloadJson)?.groupValues?.get(1) ?: "CLM-FAKE"
        val billed = Regex("\"billed_cents\"\\s*:\\s*(-?\\d+)")
            .find(payloadJson)?.groupValues?.get(1) ?: "0"
        val allowed = Regex("\"allowed_cents\"\\s*:\\s*(-?\\d+)")
            .find(payloadJson)?.groupValues?.get(1) ?: "0"
        val responsibility = Regex("\"responsibility_cents\"\\s*:\\s*(-?\\d+)")
            .find(payloadJson)?.groupValues?.get(1) ?: "0"

        return """{"claim_id":"$claimId","billed_cents":$billed,"allowed_cents":$allowed,"responsibility_cents":$responsibility,"status":"AUDITED_V2"}"""
    }

    override fun readSnapshot(): AuditRepositoryResult<AuditSnapshot> =
        AuditRepositoryResult.Ok(
            AuditSnapshot(
                claims = claimsById.values.toList(),
                rateFilings = filings.toList(),
                integritySummary = "fake-store:${claimsById.size} claims",
                provenance = ProvenanceMeta(
                    sourceKind = DataSourceKind.SQLITE_LOCAL,
                    generatorId = "fake-sqlite",
                    schemaVersion = "v2",
                    manifestDigest = manifestDigest
                )
            )
        )

    override fun upsertClaim(record: ClaimAuditRecord) {
        claimsById[record.claimId] = record
    }

    override fun queryRateFilings(
        ratingArea: String?,
        metalTier: String?,
        minApprovedPct: BigDecimal?
    ): AuditRepositoryResult<List<PaRateFiling>> =
        AuditRepositoryResult.Ok(
            filings.filter { filing ->
                (ratingArea == null || filing.ratingArea == ratingArea) &&
                    (metalTier == null || filing.metalTier.label.equals(metalTier, ignoreCase = true)) &&
                    (minApprovedPct == null || filing.approvedIncreasePct >= minApprovedPct)
            }
        )

    override fun currentManifestDigest(): String? = manifestDigest

    fun claimsSnapshot(): List<ClaimAuditRecord> = claimsById.values.toList()
}
