package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorInvalidSeverityFallbackTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState falls back to AuditFlagSeverity ALL on unrecognized severity string`() = runTest {
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )

        // 1. Pre-populate an unrecognized severity enum name in SavedStateHandle
        val invalidHandle = SavedStateHandle(
            mapOf(TEST_KEY_SELECTED_SEVERITY to "UNKNOWN_SEVERITY_BUCKET")
        )
        val viewModel = AuditInspectorViewModel(
            savedStateHandle = invalidHandle,
            repository = fakeRepository
        )
        val collectJob = launch { viewModel.feedUiState.collect {} }

        assertEquals(AuditFlagSeverity.ALL, viewModel.feedUiState.value.uiState.selectedSeverity)

        // Verify fallback to ALL does not over-filter lines matching default rating areas
        val expectedDefaultAreaLines = SamplePaClaimFixtures.allClaims.filter { line ->
            line.ratingArea in setOf("RA5", "RA7", "RA8")
        }
        assertEquals(expectedDefaultAreaLines, viewModel.feedUiState.value.filteredLines)

        // Confirm subsequent state persistence overwrites the invalid string with AuditFlagSeverity.ALL.name
        viewModel.toggleHighContrast()
        assertEquals(AuditFlagSeverity.ALL.name, invalidHandle.get<String>(TEST_KEY_SELECTED_SEVERITY))

        // Recreate ViewModel from the normalized handle and confirm AuditFlagSeverity.ALL persists
        val restoredViewModel = AuditInspectorViewModel(
            savedStateHandle = invalidHandle,
            repository = fakeRepository
        )
        val restoreJob = launch { restoredViewModel.feedUiState.collect {} }

        assertEquals(AuditFlagSeverity.ALL, restoredViewModel.feedUiState.value.uiState.selectedSeverity)
        assertEquals(expectedDefaultAreaLines, restoredViewModel.feedUiState.value.filteredLines)

        restoreJob.cancel()
        collectJob.cancel()
    }
}