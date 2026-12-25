package com.keystone.health.ui.audit

import androidx.compose.runtime.Immutable
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

@Immutable
data class AuditUiError(
    val title: String,
    val message: String,
    val retryable: Boolean,
    val canRetryLastAudit: Boolean = false
)

@Immutable
data class AuditUiState(
    val isLoadingSnapshot: Boolean = false,
    val isRunningAudit: Boolean = false,
    val claims: List<ClaimAuditRecord> = emptyList(),
    val rateFilings: List<PaRateFiling> = emptyList(),
    val provenance: ProvenanceMeta? = null,
    val selectedClaim: ClaimAuditRecord? = null,
    val isSheetVisible: Boolean = false,
    val isDismissingSheet: Boolean = false,
    val error: AuditUiError? = null,
    val lastRequest: AuditRunRequest? = null
) {
    val isBusy: Boolean
        get() = isLoadingSnapshot || isRunningAudit
}

/**
 * Coordinates [PaAuditBridgeRepository] operations and ModalBottomSheet lifecycle
 * behind a single immutable [StateFlow]<[AuditUiState]>.
 */
class AuditViewModel(
    private val repository: PaAuditBridgeRepository,
    dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
    externalScope: CoroutineScope? = null
) {
    private val ownsScope = externalScope == null
    private val scope: CoroutineScope =
        externalScope ?: CoroutineScope(SupervisorJob() + dispatcher)

    private val _uiState = MutableStateFlow(AuditUiState())
    val uiState: StateFlow<AuditUiState> = _uiState.asStateFlow()

    private var activeSnapshotJob: Job? = null
    private var activeAuditJob: Job? = null

    fun loadSnapshot() {
        activeSnapshotJob?.cancel()
        _uiState.update { state ->
            state.copy(
                isLoadingSnapshot = true,
                error = null
            )
        }
        activeSnapshotJob = scope.launch {
            when (val outcome = repository.loadAuditSnapshot()) {
                is AuditBridgeOutcome.Success -> {
                    val snap = outcome.data
                    _uiState.update { state ->
                        state.copy(
                            isLoadingSnapshot = false,
                            claims = snap.claims,
                            rateFilings = snap.rateFilings,
                            provenance = snap.provenance,
                            error = null
                        )
                    }
                }
                is AuditBridgeOutcome.Failure -> {
                    _uiState.update { state ->
                        state.copy(
                            isLoadingSnapshot = false,
                            error = toUiError(outcome.error, canRetryLastAudit = false)
                        )
                    }
                }
            }
        }
    }

    /**
     * Runs a claim audit while preserving retained [AuditUiState.claims] ledger state
     * and clearing any prior [AuditUiState.error].
     */
    fun runAudit(request: AuditRunRequest) {
        activeAuditJob?.cancel()
        _uiState.update { state ->
            state.copy(
                isRunningAudit = true,
                error = null,
                lastRequest = request
            )
        }
        activeAuditJob = scope.launch {
            when (val outcome = repository.runClaimAudit(request)) {
                is AuditBridgeOutcome.Success -> {
                    val record = outcome.data
                    _uiState.update { state ->
                        val updatedClaims = upsertClaim(state.claims, record)
                        state.copy(
                            isRunningAudit = false,
                            claims = updatedClaims,
                            selectedClaim = record,
                            isSheetVisible = true,
                            isDismissingSheet = false,
                            error = null
                        )
                    }
                }
                is AuditBridgeOutcome.Failure -> {
                    _uiState.update { state ->
                        // Retain existing claims ledger state on failure.
                        state.copy(
                            isRunningAudit = false,
                            error = toUiError(
                                outcome.error,
                                canRetryLastAudit = outcome.error.retryable
                            )
                        )
                    }
                }
            }
        }
    }

    fun retryLastAudit() {
        val pending = _uiState.value.lastRequest ?: return
        runAudit(pending)
    }

    fun openClaimSheet(claim: ClaimAuditRecord) {
        _uiState.update { state ->
            state.copy(
                selectedClaim = claim,
                isSheetVisible = true,
                isDismissingSheet = false
            )
        }
    }

    /**
     * Marks a sheet dismissal as in-flight so concurrent `hide()` / back-press
     * calls cannot trigger duplicate dismiss transitions.
     *
     * @return `true` if this caller acquired the dismiss transition, `false` if already dismissing.
     */
    fun beginSheetDismiss(): Boolean {
        val current = _uiState.value
        if (!current.isSheetVisible || current.isDismissingSheet) {
            return false
        }
        _uiState.update { it.copy(isDismissingSheet = true) }
        return true
    }

    /**
     * Completes sheet dismissal. Set [clearSelection] to `false` for transient
     * hides (e.g., configuration change or temporary navigation) to retain [selectedClaim].
     */
    fun completeSheetDismiss(clearSelection: Boolean = true) {
        _uiState.update { state ->
            state.copy(
                isSheetVisible = false,
                isDismissingSheet = false,
                selectedClaim = if (clearSelection) null else state.selectedClaim
            )
        }
    }

    fun dismissError() {
        _uiState.update { it.copy(error = null) }
    }

    fun clear() {
        if (ownsScope) {
            scope.cancel()
        }
    }

    private fun upsertClaim(
        existing: List<ClaimAuditRecord>,
        record: ClaimAuditRecord
    ): List<ClaimAuditRecord> {
        val idx = existing.indexOfFirst { it.claimId == record.claimId }
        return if (idx >= 0) {
            existing.toMutableList().apply { set(idx, record) }
        } else {
            listOf(record) + existing
        }
    }

    private fun toUiError(
        err: AuditBridgeError,
        canRetryLastAudit: Boolean
    ): AuditUiError {
        val title = when (err) {
            is AuditBridgeError.Timeout -> "Audit Timeout"
            is AuditBridgeError.MalformedPayload -> "Invalid Bridge Payload"
            is AuditBridgeError.PythonRuntimeUnavailable -> "Audit Engine Unavailable"
            is AuditBridgeError.IntegrityViolation -> "Integrity Verification Failed"
            is AuditBridgeError.StorageFailure -> "Audit Storage Error"
        }
        return AuditUiError(
            title = title,
            message = err.message,
            retryable = err.retryable,
            canRetryLastAudit = canRetryLastAudit && err.retryable
        )
    }
}
