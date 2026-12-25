package com.keystone.health.ui.audit

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.withTimeout

/**
 * Typed failure surface exposed by [PaAuditBridgeRepository] to [AuditViewModel]
 * so bridge timeouts, malformed payloads, and runtime failures map cleanly to
 * recoverable UI error states.
 */
sealed interface AuditBridgeError {
    val message: String
    val retryable: Boolean

    data class Timeout(
        override val message: String = "Audit engine timed out. Please retry.",
        override val retryable: Boolean = true
    ) : AuditBridgeError

    data class MalformedPayload(
        override val message: String,
        override val retryable: Boolean = false
    ) : AuditBridgeError

    data class PythonRuntimeUnavailable(
        override val message: String,
        override val retryable: Boolean = true
    ) : AuditBridgeError

    data class IntegrityViolation(
        override val message: String,
        override val retryable: Boolean = false
    ) : AuditBridgeError

    data class StorageFailure(
        override val message: String,
        override val retryable: Boolean = true
    ) : AuditBridgeError
}

sealed interface AuditBridgeOutcome<out T> {
    data class Success<T>(val data: T) : AuditBridgeOutcome<T>
    data class Failure(val error: AuditBridgeError) : AuditBridgeOutcome<Nothing>
}

interface PaAuditBridgeRepository {
    suspend fun loadAuditSnapshot(): AuditBridgeOutcome<AuditSnapshot>

    suspend fun runClaimAudit(request: AuditRunRequest): AuditBridgeOutcome<ClaimAuditRecord>
}

/**
 * Hardened repository boundary wrapping [KeystoneAuditRepository] with:
 * - bounded execution timeout (never hanging UI collection)
 * - strict [CancellationException] propagation
 * - payload validation against empty/malformed bridge results
 */
class DefaultPaAuditBridgeRepository(
    private val delegate: KeystoneAuditRepository,
    private val timeoutMs: Long = 10_000L
) : PaAuditBridgeRepository {

    init {
        require(timeoutMs > 0L) { "timeoutMs must be positive" }
    }

    override suspend fun loadAuditSnapshot(): AuditBridgeOutcome<AuditSnapshot> =
        executeGuarded {
            when (val result = delegate.loadSnapshot()) {
                is AuditRepositoryResult.Ok -> {
                    val snapshot = result.value
                    if (snapshot.integritySummary.isBlank()) {
                        AuditBridgeOutcome.Failure(
                            AuditBridgeError.MalformedPayload("Snapshot missing integritySummary")
                        )
                    } else {
                        AuditBridgeOutcome.Success(snapshot)
                    }
                }
                is AuditRepositoryResult.Err -> AuditBridgeOutcome.Failure(mapRepoError(result))
            }
        }

    override suspend fun runClaimAudit(
        request: AuditRunRequest
    ): AuditBridgeOutcome<ClaimAuditRecord> =
        executeGuarded {
            when (val result = delegate.runAudit(request)) {
                is AuditRepositoryResult.Ok -> {
                    val record = result.value
                    if (record.claimId.isBlank() || record.totalAllowedCents > record.totalBilledCents) {
                        AuditBridgeOutcome.Failure(
                            AuditBridgeError.MalformedPayload(
                                "Bridge returned invalid claim audit payload for ${request.claimId}"
                            )
                        )
                    } else {
                        AuditBridgeOutcome.Success(record)
                    }
                }
                is AuditRepositoryResult.Err -> AuditBridgeOutcome.Failure(mapRepoError(result))
            }
        }

    private suspend fun <T> executeGuarded(
        block: suspend () -> AuditBridgeOutcome<T>
    ): AuditBridgeOutcome<T> {
        return try {
            withTimeout(timeoutMs) {
                block()
            }
        } catch (timeout: TimeoutCancellationException) {
            AuditBridgeOutcome.Failure(
                AuditBridgeError.Timeout(
                    message = "Audit bridge timed out after ${timeoutMs}ms: ${timeout.message ?: "timeout"}"
                )
            )
        } catch (cancel: CancellationException) {
            // Always propagate structured coroutine cancellation.
            throw cancel
        } catch (iae: IllegalArgumentException) {
            AuditBridgeOutcome.Failure(
                AuditBridgeError.MalformedPayload(
                    message = iae.message ?: "Malformed bridge payload"
                )
            )
        } catch (t: Throwable) {
            AuditBridgeOutcome.Failure(
                AuditBridgeError.StorageFailure(
                    message = t.message ?: t::class.java.simpleName,
                    retryable = true
                )
            )
        }
    }

    private fun mapRepoError(err: AuditRepositoryResult.Err): AuditBridgeError =
        when (err.code) {
            AuditErrorCode.PYTHON_BRIDGE_FAILURE,
            AuditErrorCode.MISSING_SOURCE_MODULE ->
                AuditBridgeError.PythonRuntimeUnavailable(err.message, retryable = err.retryable)

            AuditErrorCode.CRYPTO_VERIFY_FAILED ->
                AuditBridgeError.IntegrityViolation(err.message, retryable = false)

            AuditErrorCode.SCHEMA_MISMATCH,
            AuditErrorCode.INVALID_LEDGER_INVARIANT ->
                AuditBridgeError.MalformedPayload(err.message, retryable = false)

            AuditErrorCode.DB_UNAVAILABLE ->
                AuditBridgeError.StorageFailure(err.message, retryable = err.retryable)
        }
}
