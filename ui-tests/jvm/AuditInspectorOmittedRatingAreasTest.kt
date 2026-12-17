package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

private const val TEST_KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorOmittedRatingAreasTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState restores default rating areas when SavedStateHandle omits selectedRatingAreas`() = runTest {
        val expectedDefaultAreas = setOf("RA5", "RA7", "RA8")
        val handle = SavedStateHandle(
            mapOf(
                "audit_selected_severity" to AuditFlagSeverity.ALL.name,
                "audit_selected_mode_index" to 1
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

        val restoredAreas = viewModel.feedUiState.value.uiState.selectedRatingAreas
        assertEquals(expectedDefaultAreas, restoredAreas)

        val expectedFilteredLines = SamplePaClaimFixtures.allClaims.filter { line ->
            line.ratingArea in expectedDefaultAreas
        }
        assertEquals(expectedFilteredLines, viewModel.feedUiState.value.filteredLines)

        // Confirm subsequent state persistence writes the restored default rating areas to SavedStateHandle
        viewModel.toggleHighContrast()
        val persistedRaw = handle.get<Any>(TEST_KEY_SELECTED_RATING_AREAS)
        assertNotNull(persistedRaw)

        val persistedSet: Set<String> = when (persistedRaw) {
            is Set<*> -> persistedRaw.filterIsInstance<String>().toSet()
            is Collection<*> -> persistedRaw.filterIsInstance<String>().toSet()
            is Array<*> -> persistedRaw.filterIsInstance<String>().toSet()
            else -> emptySet()
        }
        assertEquals(expectedDefaultAreas, persistedSet)

        collectJob.cancel()
    }
}