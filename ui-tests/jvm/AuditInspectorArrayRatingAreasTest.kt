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
class AuditInspectorArrayRatingAreasTest {

    @JvmField
    @RegisterExtension
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `restoreUiState handles an Array stored under selectedRatingAreas`() = runTest {
        val validRatingAreaPattern = Regex("^RA[1-9]$")
        val defaultAreas = setOf("RA5", "RA7", "RA8")
        val fakeRepository = FakeClaimAuditRepository(
            initialLines = SamplePaClaimFixtures.allClaims
        )

        val arrayPayloads: List<Pair<Any, Set<String>>> = listOf(
            arrayOf("RA5", "RA8") to setOf("RA5", "RA8"),
            arrayOf<Any?>("RA7", 42, null, "BAD_AREA", "RA5") to setOf("RA5", "RA7"),
            intArrayOf(5, 7, 8) to defaultAreas
        )

        for ((arrayPayload, expectedAreas) in arrayPayloads) {
            val handle = SavedStateHandle(
                mapOf(
                    TEST_KEY_SELECTED_RATING_AREAS to arrayPayload,
                    "audit_selected_severity" to AuditFlagSeverity.ALL.name,
                    "audit_selected_mode_index" to 0
                )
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

            assertEquals(expectedAreas, restoredAreas)

            val expectedFilteredLines = SamplePaClaimFixtures.allClaims.filter { line ->
                line.ratingArea in expectedAreas
            }
            assertEquals(expectedFilteredLines, viewModel.feedUiState.value.filteredLines)

            // Confirm subsequent state persistence normalizes SavedStateHandle to a clean Set<String>
            viewModel.toggleHighContrast()
            val persistedRaw = handle.get<Any>(TEST_KEY_SELECTED_RATING_AREAS)
            assertNotNull(persistedRaw)

            val persistedSet: Set<String> = when (persistedRaw) {
                is Set<*> -> persistedRaw.filterIsInstance<String>()
                is Collection<*> -> persistedRaw.filterIsInstance<String>()
                is Array<*> -> persistedRaw.filterIsInstance<String>()
                else -> emptyList()
            }
                .map { it.trim() }
                .filter { validRatingAreaPattern.matches(it) }
                .toSet()

            assertEquals(expectedAreas, persistedSet)

            // Recreate ViewModel from the normalized handle and confirm restoration stays consistent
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
}