package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

private const val TEST_KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorExplicitEmptyRatingAreasTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState preserves explicit empty rating area set stored in SavedStateHandle`() = runTest {
        val handle = SavedStateHandle(
            mapOf(
                TEST_KEY_SELECTED_RATING_AREAS to emptySet<String>(),
                "audit_selected_severity" to AuditFlagSeverity.ALL.name,
                "audit_selected_mode_index" to 0
            )
        )
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )
        val viewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val collectJob = launch { viewModel.feedUiState.collect {} }

        // Explicit empty set in SavedStateHandle must stay empty rather than reverting to defaults
        assertTrue(viewModel.feedUiState.value.uiState.selectedRatingAreas.isEmpty())
        assertTrue(viewModel.feedUiState.value.filteredLines.isEmpty())

        // Subsequent state mutation must keep the persisted rating area set empty
        viewModel.toggleHighContrast()
        assertTrue(viewModel.feedUiState.value.uiState.selectedRatingAreas.isEmpty())

        val persistedRaw = handle.get<Any>(TEST_KEY_SELECTED_RATING_AREAS)
        assertNotNull(persistedRaw)
        val persistedSet: Set<String> = when (persistedRaw) {
            is Set<*> -> persistedRaw.filterIsInstance<String>().toSet()
            is Collection<*> -> persistedRaw.filterIsInstance<String>().toSet()
            is Array<*> -> persistedRaw.filterIsInstance<String>().toSet()
            else -> setOf("__UNEXPECTED__")
        }
        assertTrue(persistedSet.isEmpty())

        // Recreate ViewModel from SavedStateHandle and verify empty rating areas survive restoration
        val restoredViewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val restoreJob = launch { restoredViewModel.feedUiState.collect {} }

        assertEquals(emptySet<String>(), restoredViewModel.feedUiState.value.uiState.selectedRatingAreas)
        assertTrue(restoredViewModel.feedUiState.value.filteredLines.isEmpty())

        restoreJob.cancel()
        collectJob.cancel()
    }
}