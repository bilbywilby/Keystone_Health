package com.keystone.health.ui.audit

import androidx.lifecycle.SavedStateHandle
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

private const val TEST_KEY_SELECTED_RATING_AREAS = "audit_selected_rating_areas"

@OptIn(ExperimentalCoroutinesApi::class)
class AuditInspectorHeterogeneousRatingAreasTest {

    private data class OpaqueRatingToken(val code: Int)

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState ignores non-String elements in heterogeneous rating area collection`() = runTest {
        val heterogeneousStoredAreas: List<Any?> = listOf(
            "RA5",
            42,
            999L,
            true,
            null,
            OpaqueRatingToken(8),
            "RA8"
        )
        val expectedValidAreas = setOf("RA5", "RA8")
        val validRatingAreaPattern = Regex("^RA[1-9]$")

        val handle = SavedStateHandle(
            mapOf(
                TEST_KEY_SELECTED_RATING_AREAS to heterogeneousStoredAreas,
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

        val restoredAreas = viewModel.feedUiState.value.uiState.selectedRatingAreas
            .filterIsInstance<String>()
            .map { it.trim() }
            .filter { validRatingAreaPattern.matches(it) }
            .toSet()

        assertEquals(expectedValidAreas, restoredAreas)

        val expectedFilteredLines = SamplePaClaimFixtures.allClaims.filter { line ->
            line.ratingArea in expectedValidAreas
        }
        assertEquals(expectedFilteredLines, viewModel.feedUiState.value.filteredLines)

        // Confirm subsequent state persistence strips non-String items from SavedStateHandle
        viewModel.toggleHighContrast()
        val persistedRaw = handle.get<Any>(TEST_KEY_SELECTED_RATING_AREAS)
        assertNotNull(persistedRaw)

        val persistedStrings: Set<String> = when (persistedRaw) {
            is Set<*> -> persistedRaw.filterIsInstance<String>()
            is Collection<*> -> persistedRaw.filterIsInstance<String>()
            is Array<*> -> persistedRaw.filterIsInstance<String>()
            else -> emptyList()
        }
            .map { it.trim() }
            .filter { validRatingAreaPattern.matches(it) }
            .toSet()

        assertEquals(expectedValidAreas, persistedStrings)

        // Recreate ViewModel from the sanitized SavedStateHandle and verify state survives
        val restoredViewModel = AuditInspectorViewModel(
            savedStateHandle = handle,
            repository = fakeRepository
        )
        val restoreJob = launch { restoredViewModel.feedUiState.collect {} }

        assertEquals(expectedFilteredLines, restoredViewModel.feedUiState.value.filteredLines)

        restoreJob.cancel()
        collectJob.cancel()
    }
}