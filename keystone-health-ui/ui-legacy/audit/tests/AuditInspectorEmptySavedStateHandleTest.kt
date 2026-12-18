package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

private const val TEST_KEY_SELECTED_MODE_INDEX = "audit_selected_mode_index"
private const val TEST_KEY_SELECTED_SEVERITY = "audit_selected_severity"
private const val TEST_KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorEmptySavedStateHandleTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `AuditInspectorViewModel initializes cleanly with an empty default SavedStateHandle`() = runTest {
        val expectedDefaultAreas = setOf("RA5", "RA7", "RA8")
        val expectedFilteredLines = SamplePaClaimFixtures.allClaims.filter { line ->
            line.ratingArea in expectedDefaultAreas
        }
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )

        val emptyHandle = SavedStateHandle()
        val viewModel = AuditInspectorViewModel(
            savedStateHandle = emptyHandle,
            repository = fakeRepository
        )
        val collectJob = launch { viewModel.feedUiState.collect {} }

        val uiState = viewModel.feedUiState.value.uiState
        assertEquals(0, uiState.selectedModeIndex)
        assertEquals(AuditFlagSeverity.ALL, uiState.selectedSeverity)
        assertEquals(expectedDefaultAreas, uiState.selectedRatingAreas)
        assertEquals(expectedFilteredLines, viewModel.feedUiState.value.filteredLines)

        // Confirm subsequent state persistence populates normalized values in SavedStateHandle
        viewModel.toggleHighContrast()
        assertNotNull(emptyHandle.get<Int>(TEST_KEY_SELECTED_MODE_INDEX))
        assertEquals(AuditFlagSeverity.ALL.name, emptyHandle.get<String>(TEST_KEY_SELECTED_SEVERITY))

        val persistedAreasRaw = emptyHandle.get<Any>(TEST_KEY_SELECTED_RATING_AREAS)
        assertNotNull(persistedAreasRaw)
        val persistedAreas: Set<String> = when (persistedAreasRaw) {
            is Set<*> -> persistedAreasRaw.filterIsInstance<String>().toSet()
            is Collection<*> -> persistedAreasRaw.filterIsInstance<String>().toSet()
            is Array<*> -> persistedAreasRaw.filterIsInstance<String>().toSet()
            else -> emptySet()
        }
        assertEquals(expectedDefaultAreas, persistedAreas)

        // Recreate ViewModel from the populated handle and verify state survives
        val restoredViewModel = AuditInspectorViewModel(
            savedStateHandle = emptyHandle,
            repository = fakeRepository
        )
        val restoreJob = launch { restoredViewModel.feedUiState.collect {} }

        assertEquals(AuditFlagSeverity.ALL, restoredViewModel.feedUiState.value.uiState.selectedSeverity)
        assertEquals(expectedDefaultAreas, restoredViewModel.feedUiState.value.uiState.selectedRatingAreas)
        assertEquals(expectedFilteredLines, restoredViewModel.feedUiState.value.filteredLines)

        restoreJob.cancel()
        collectJob.cancel()
    }
}