package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

private const val TEST_KEY_SELECTED_SEVERITY = "audit_selected_severity"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorBlankSeverityFallbackTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState falls back to AuditFlagSeverity ALL on empty or blank severity string`() = runTest {
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )
        val expectedDefaultAreaLines = SamplePaClaimFixtures.allClaims.filter { line ->
            line.ratingArea in setOf("RA5", "RA7", "RA8")
        }

        // 1. Pre-populate an empty string in SavedStateHandle
        val emptyHandle = SavedStateHandle(
            mapOf(TEST_KEY_SELECTED_SEVERITY to "")
        )
        val emptyViewModel = AuditInspectorViewModel(
            savedStateHandle = emptyHandle,
            repository = fakeRepository
        )
        val emptyJob = launch { emptyViewModel.feedUiState.collect {} }

        assertEquals(AuditFlagSeverity.ALL, emptyViewModel.feedUiState.value.uiState.selectedSeverity)
        assertEquals(expectedDefaultAreaLines, emptyViewModel.feedUiState.value.filteredLines)

        emptyViewModel.toggleLargeText()
        assertEquals(AuditFlagSeverity.ALL.name, emptyHandle.get<String>(TEST_KEY_SELECTED_SEVERITY))
        emptyJob.cancel()

        // 2. Pre-populate a whitespace-only string in SavedStateHandle
        val blankHandle = SavedStateHandle(
            mapOf(TEST_KEY_SELECTED_SEVERITY to "   \t\n ")
        )
        val blankViewModel = AuditInspectorViewModel(
            savedStateHandle = blankHandle,
            repository = fakeRepository
        )
        val blankJob = launch { blankViewModel.feedUiState.collect {} }

        assertEquals(AuditFlagSeverity.ALL, blankViewModel.feedUiState.value.uiState.selectedSeverity)
        assertEquals(expectedDefaultAreaLines, blankViewModel.feedUiState.value.filteredLines)

        blankViewModel.toggleLargeText()
        assertEquals(AuditFlagSeverity.ALL.name, blankHandle.get<String>(TEST_KEY_SELECTED_SEVERITY))

        // Recreate from the normalized handle and confirm AuditFlagSeverity.ALL persists across process restoration
        val restoredViewModel = AuditInspectorViewModel(
            savedStateHandle = blankHandle,
            repository = fakeRepository
        )
        val restoreJob = launch { restoredViewModel.feedUiState.collect {} }

        assertEquals(AuditFlagSeverity.ALL, restoredViewModel.feedUiState.value.uiState.selectedSeverity)
        assertEquals(expectedDefaultAreaLines, restoredViewModel.feedUiState.value.filteredLines)

        restoreJob.cancel()
        blankJob.cancel()
    }
}