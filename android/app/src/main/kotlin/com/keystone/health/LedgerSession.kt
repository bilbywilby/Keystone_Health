package com.keystone.health

import com.keystone.health.ledger.LedgerTransferResult
import com.keystone.health.ledger.SafLedgerStore
import com.keystone.health.ledger.ScrubbedLedgerEntry

data class LedgerUiState(
    val entries: List<ScrubbedLedgerEntry> = emptyList(),
    val busy: Boolean = false,
    val status: String = "Ready.",
)

/**
 * Dependency-free SAF ledger state machine.
 *
 * Survives configuration changes by being retained from the Activity
 * (`onRetainNonConfigurationInstance`) and is host-testable because it only
 * depends on [SafLedgerStore] and plain data classes. Committed entries are
 * replaced only after a successful transfer; failures keep the prior state.
 */
class LedgerSession(private val store: SafLedgerStore) {

    var state: LedgerUiState = LedgerUiState()
        private set

    fun importFrom(locator: String): LedgerUiState {
        state = state.copy(busy = true, status = "Reading and validating ledger...")
        val result = store.importFrom(locator)
        state = when (result) {
            is LedgerTransferResult.Success -> state.copy(
                entries = result.value,
                busy = false,
                status = "Imported ${result.value.size} scrubbed ledger entries.",
            )
            is LedgerTransferResult.Failure -> state.copy(
                busy = false,
                status = "Import rejected: ${result.code}",
            )
        }
        return state
    }

    fun exportTo(locator: String): LedgerUiState {
        state = state.copy(busy = true, status = "Writing scrubbed ledger...")
        val result = store.exportTo(locator, state.entries)
        state = when (result) {
            is LedgerTransferResult.Success -> state.copy(
                busy = false,
                status = "Exported ${result.value} scrubbed ledger entries.",
            )
            is LedgerTransferResult.Failure -> state.copy(
                busy = false,
                status = "Export failed: ${result.code}",
            )
        }
        return state
    }
}
