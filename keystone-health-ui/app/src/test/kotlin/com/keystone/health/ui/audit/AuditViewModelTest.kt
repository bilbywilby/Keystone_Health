package com.keystone.health.ui.audit

import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDate
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest

@OptIn(ExperimentalCoroutinesApi::class)
class AuditViewModelTest {

    private fun sampleClaim(id: String = "CLM-1001") = ClaimAuditRecord(
        claimId = id,
        providerName = "Keystone Regional",
        carrierName = "Highmark",
        ratingArea = "RA1",
        serviceDate = "2026-10-01",
        appealDeadline = "2027-02-01",
        status = AuditStatus.FLAGGED_OVERCHARGE,
        totalBilledCents = 150_000L,
        totalAllowedCents = 90_000L,
        patientResponsibilityCents = 25_000L,
        statuteCitations = listOf("40 P.S. § 991.2101"),
        lineItems = listOf(
            ClaimLineItem(
                lineId = "L1",
                cptCode = "99213",
                description = "Office visit",
                units = 1,
                billedCents = 150_000L,
                allowedCents = 90_000L,
                benchmarkCents = 60_000L
            )
        )
    )

    private fun sampleRequest(id: String = "CLM-2002") = AuditRunRequest(
        claimId = id,
        ratingArea = "RA1",
        serviceDate = LocalDate.of(2026, 11, 1),
        billedCents = 200_000L,
        allowedCents = 120_000L,
        responsibilityCents = 30_000L
    )

    private class FakeKeystoneAuditRepository(
        var snapshotResult: AuditRepositoryResult<AuditSnapshot>,
        var auditHandler: suspend (AuditRunRequest) -> AuditRepositoryResult<ClaimAuditRecord>
    ) : KeystoneAuditRepository {
        override suspend fun loadSnapshot(): AuditRepositoryResult<AuditSnapshot> = snapshotResult

        override suspend fun runAudit(request: AuditRunRequest): AuditRepositoryResult<ClaimAuditRecord> =
            auditHandler(request)

        override suspend fun queryRateFilings(
            ratingArea: String?,
            metalTier: String?,
            minApprovedPct: BigDecimal?
        ): AuditRepositoryResult<List<PaRateFiling>> = AuditRepositoryResult.Ok(emptyList())

        override suspend fun verifyBundleDigest(expectedSha256Hex: String): AuditRepositoryResult<Boolean> =
            AuditRepositoryResult.Ok(true)
    }

    @Test
    fun loadSnapshot_transitionsIdleToLoadingToSuccess() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        val snap = AuditSnapshot(
            claims = listOf(sampleClaim("CLM-1001")),
            rateFilings = emptyList(),
            integritySummary = "sha256:verified",
            provenance = ProvenanceMeta(
                sourceKind = DataSourceKind.CHAQUOPY_AUDIT_V2,
                generatorId = "src.audit_engine:chaquopy",
                schemaVersion = "v2",
                verifiedAtUtc = Instant.parse("2026-12-25T00:00:00Z")
            )
        )
        val fakeRepo = FakeKeystoneAuditRepository(
            snapshotResult = AuditRepositoryResult.Ok(snap),
            auditHandler = { AuditRepositoryResult.Ok(sampleClaim(it.claimId)) }
        )
        val bridge = DefaultPaAuditBridgeRepository(fakeRepo, timeoutMs = 5_000L)
        val vm = AuditViewModel(bridge, dispatcher = dispatcher, externalScope = backgroundScope)

        assertFalse(vm.uiState.value.isLoadingSnapshot)
        vm.loadSnapshot()
        assertTrue(vm.uiState.value.isLoadingSnapshot)
        assertNull(vm.uiState.value.error)

        advanceUntilIdle()
        val state = vm.uiState.value
        assertFalse(state.isLoadingSnapshot)
        assertEquals(1, state.claims.size)
        assertEquals("CLM-1001", state.claims.first().claimId)
        assertNull(state.error)
    }

    @Test
    fun newAuditClearsPriorErrorWithoutWipingRetainedLedgerAndSupportsRetry() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        val initialClaim = sampleClaim("CLM-1001")
        val snap = AuditSnapshot(
            claims = listOf(initialClaim),
            rateFilings = emptyList(),
            integritySummary = "ok",
            provenance = ProvenanceMeta(
                sourceKind = DataSourceKind.CHAQUOPY_AUDIT_V2,
                generatorId = "src.audit_engine:chaquopy",
                schemaVersion = "v2"
            )
        )
        var shouldFail = true
        val fakeRepo = FakeKeystoneAuditRepository(
            snapshotResult = AuditRepositoryResult.Ok(snap),
            auditHandler = { req ->
                if (shouldFail) {
                    AuditRepositoryResult.Err(
                        code = AuditErrorCode.PYTHON_BRIDGE_FAILURE,
                        message = "Python bridge cold start failed",
                        retryable = true
                    )
                } else {
                    AuditRepositoryResult.Ok(sampleClaim(req.claimId))
                }
            }
        )
        val bridge = DefaultPaAuditBridgeRepository(fakeRepo, timeoutMs = 5_000L)
        val vm = AuditViewModel(bridge, dispatcher = dispatcher, externalScope = backgroundScope)

        vm.loadSnapshot()
        advanceUntilIdle()
        assertEquals(1, vm.uiState.value.claims.size)

        // First audit fails -> error set, retained claims preserved
        vm.runAudit(sampleRequest("CLM-2002"))
        advanceUntilIdle()
        val errState = vm.uiState.value
        assertNotNull(errState.error)
        assertTrue(errState.error!!.canRetryLastAudit)
        assertEquals(listOf("CLM-1001"), errState.claims.map { it.claimId })

        // Retry succeeds -> prior error cleared immediately, new claim added, sheet opened
        shouldFail = false
        vm.retryLastAudit()
        assertNull(vm.uiState.value.error)
        assertTrue(vm.uiState.value.isRunningAudit)

        advanceUntilIdle()
        val okState = vm.uiState.value
        assertFalse(okState.isRunningAudit)
        assertNull(okState.error)
        assertEquals(listOf("CLM-2002", "CLM-1001"), okState.claims.map { it.claimId })
        assertTrue(okState.isSheetVisible)
        assertEquals("CLM-2002", okState.selectedClaim?.claimId)
    }

    @Test
    fun bridgeMapsTimeoutMalformedPayloadAndPropagatesCancellation() = runTest {
        // 1. Timeout
        val slowRepo = FakeKeystoneAuditRepository(
            snapshotResult = AuditRepositoryResult.Err(AuditErrorCode.DB_UNAVAILABLE, "unused"),
            auditHandler = {
                delay(500L)
                AuditRepositoryResult.Ok(sampleClaim(it.claimId))
            }
        )
        val timeoutBridge = DefaultPaAuditBridgeRepository(slowRepo, timeoutMs = 50L)
        val timeoutOutcome = timeoutBridge.runClaimAudit(sampleRequest("CLM-TIMEOUT"))
        assertTrue(timeoutOutcome is AuditBridgeOutcome.Failure)
        assertTrue((timeoutOutcome as AuditBridgeOutcome.Failure).error is AuditBridgeError.Timeout)

        // 2. Malformed snapshot (blank integritySummary)
        val blankIntegritySnap = AuditSnapshot(
            claims = emptyList(),
            rateFilings = emptyList(),
            integritySummary = "   ",
            provenance = ProvenanceMeta(
                sourceKind = DataSourceKind.PLACEHOLDER,
                generatorId = "test",
                schemaVersion = "v2"
            )
        )
        val malformedRepo = FakeKeystoneAuditRepository(
            snapshotResult = AuditRepositoryResult.Ok(blankIntegritySnap),
            auditHandler = { AuditRepositoryResult.Ok(sampleClaim(it.claimId)) }
        )
        val malformedOutcome = DefaultPaAuditBridgeRepository(malformedRepo).loadAuditSnapshot()
        assertTrue(malformedOutcome is AuditBridgeOutcome.Failure)
        assertTrue(
            (malformedOutcome as AuditBridgeOutcome.Failure).error is AuditBridgeError.MalformedPayload
        )

        // 3. CancellationException must propagate
        val cancelRepo = FakeKeystoneAuditRepository(
            snapshotResult = AuditRepositoryResult.Err(AuditErrorCode.DB_UNAVAILABLE, "unused"),
            auditHandler = { throw CancellationException("caller cancelled") }
        )
        assertFailsWith<CancellationException> {
            DefaultPaAuditBridgeRepository(cancelRepo).runClaimAudit(sampleRequest("CLM-CANCEL"))
        }
    }

    @Test
    fun sheetDismissalGuardsAgainstDoubleDismissAndSupportsTransientHide() = runTest {
        val dispatcher = StandardTestDispatcher(testScheduler)
        val fakeRepo = FakeKeystoneAuditRepository(
            snapshotResult = AuditRepositoryResult.Err(AuditErrorCode.DB_UNAVAILABLE, "unused"),
            auditHandler = { AuditRepositoryResult.Ok(sampleClaim(it.claimId)) }
        )
        val vm = AuditViewModel(
            DefaultPaAuditBridgeRepository(fakeRepo),
            dispatcher = dispatcher,
            externalScope = backgroundScope
        )

        val claim = sampleClaim("CLM-SHEET")
        vm.openClaimSheet(claim)
        assertTrue(vm.uiState.value.isSheetVisible)
        assertEquals(claim, vm.uiState.value.selectedClaim)

        // Double-dismiss guard: first wins, second returns false
        assertTrue(vm.beginSheetDismiss())
        assertFalse(vm.beginSheetDismiss())
        assertTrue(vm.uiState.value.isDismissingSheet)

        // Transient hide retains selectedClaim
        vm.completeSheetDismiss(clearSelection = false)
        assertFalse(vm.uiState.value.isSheetVisible)
        assertFalse(vm.uiState.value.isDismissingSheet)
        assertEquals("CLM-SHEET", vm.uiState.value.selectedClaim?.claimId)

        // Re-open and full dismiss clears selection
        vm.openClaimSheet(claim)
        assertTrue(vm.beginSheetDismiss())
        vm.completeSheetDismiss(clearSelection = true)
        assertFalse(vm.uiState.value.isSheetVisible)
        assertNull(vm.uiState.value.selectedClaim)
    }
}
