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
class AuditInspectorMapRatingAreasTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState handles a Map stored under selectedRatingAreas`() = runTest {
        val expectedDefaultAreas = setOf("RA5", "RA7", "RA8")
        val expectedFilteredLines = SamplePaClaimFixtures.allClaims.filter { line ->
            line.ratingArea in expectedDefaultAreas
        }
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )

        val mapPayloads: List<Map<Any, Any>> = listOf(
            mapOf("RA5" to true, "RA7" to true, "RA8" to false),
            mapOf(1 to "RA5", 2 to "RA8"),
            emptyMap<String, Any>()
        )

        for (mapPayload in mapPayloads) {
            val handle = SavedStateHandle(
                mapOf(
                    TEST_KEY_SELECTED_RATING_AREAS to mapPayload,
                    "audit_selected_severity" to AuditFlagSeverity.ALL.name,
                    "audit_selected_mode_index" to 0
                )
            )
            val viewModel = AuditInspectorViewModel(
                savedStateHandle = handle,
                repository = fakeRepository
            )
            val collectJob = launch { viewModel.feedUiState.collect {} }

            assertEquals(expectedDefaultAreas, viewModel.feedUiState.value.uiState.selectedRatingAreas)
            assertEquals(expectedFilteredLines, viewModel.feedUiState.value.filteredLines)

            // Confirm subsequent state persistence normalizes SavedStateHandle to the default rating area set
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

            // Recreate ViewModel from the normalized handle and confirm restoration stays stable
            val restoredViewModel = AuditInspectorViewModel(
                savedStateHandle = handle,
                repository = fakeRepository
            )
            val restoreJob = launch { restoredViewModel.feedUiState.collect {} }

            assertEquals(expectedDefaultAreas, restoredViewModel.feedUiState.value.uiState.selectedRatingAreas)
            assertEquals(expectedFilteredLines, restoredViewModel.feedUiState.value.filteredLines)

            restoreJob.cancel()
            collectJob.cancel()
        }
    }
}